# -*- coding: utf-8 -*-
"""LAÇO PROFESSOR / ALUNO DO SCANNER. Claude, 06/12/2026 (infraestrutura; números são FORA DO NERAEL).

Pedido do doug: a réplica do BMO não ficou igual ao arquivo certo que já existe (a superfície não sai reta). Então:
- PROFESSOR = o arquivo certo (STL do Printables, montado) fotografado pelo Blender de ângulos conhecidos
  (ferramentas/gabarito_professor_blender.py). Ele sabe a resposta.
- ALUNO = o motor do SCAN3D (fotogrametria.py para objeto com desenho; escanear.py, o motor de rastreio de vídeo
  girando, para objeto liso). Ele escaneia as fotos sem saber a resposta.
- Cada ciclo: o aluno escaneia, o professor corrige: mede a distância da superfície escaneada para a verdadeira e
  separa o erro POR ÂNGULO (de que lado do objeto errou: frente, lados, costas, topo) e por tipo (sobrou / faltou /
  não ficou reto). Pelo ângulo e pelo tipo do erro escolhe o ajuste do motor; só fica o que sobe (regra do doug).
- Roda sozinho no executor sem Claude, milhares de ciclos, até a meta (100% da superfície dentro da tolerância) ou PARAR.

Uso: python laco_professor_aluno.py [--ciclos N] [--minutos M] [--casos pasta1;pasta2] [--relatorio]
Estado em DADOS/laco_professor/estado.json; histórico em historico.jsonl; PARAR.txt para parar.
"""
import argparse
import copy
import json
import math
import os
import random
import sys
import time
import traceback

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, ".."))
sys.path.insert(0, RAIZ)
from scan3d import fotogrametria as FG   # noqa: E402
from scan3d import modelagem as M        # noqa: E402
from qualidade.calibracao import meta_atingida, sem_regressao

PASTA = os.path.join(RAIZ, "DADOS", "laco_professor")
CACHE = os.path.join(PASTA, "cache_cameras")
ESTADO = os.path.join(PASTA, "estado.json")
HIST = os.path.join(PASTA, "historico.jsonl")
PARAR = os.path.join(PASTA, "PARAR.txt")
CASOS_PADRAO = [os.path.join(RAIZ, "DADOS", "professor_bmo", "textura_48"),
                os.path.join(RAIZ, "DADOS", "professor_bmo", "lisa_video_144"),
                os.path.join(RAIZ, "DADOS", "gabarito_foto", "robo_textura_32")]

# motor de partida (o que o SCAN3D usa hoje) e o espaço de ajustes que o laço pode mexer
MOTOR_INICIAL = dict(
    foto=dict(TOLERA=0, FOLGA_PX=0.0, SIGMA=0.8, SUAVIZAR=3, res=200, RETIFICAR=None, FECHAR_BURACOS=True, RAIOS_LIVRES=None),
    video=dict(n_chaves=14, res=128, simetria=True, pitch=10.0, RETIFICAR=None),
)
RETIF_PADRAO = dict(angulo_graus=12.0, area_min_frac=0.004, forca=1.0, prender=0.05)


def tolerancia_mm(altura):
    """Tolerância do 'acertou': 1 mm ou 1% da altura (o que for maior). Bico comum de impressora = 0,4 mm."""
    return max(1.0, 0.01 * altura)


# ===================================================================== professor: verdade e medida
def verdade_em_y(pasta):
    """STL do professor (Z para cima, Blender) -> eixos do SCAN3D (Y para cima, Z frente), base em y=0, centrado."""
    m = M.ler_stl(os.path.join(pasta, "verdade.stl"))
    v = np.asarray(m.v, np.float64)
    v = np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)
    v[:, 1] -= v[:, 1].min()
    v[:, 0] -= (v[:, 0].min() + v[:, 0].max()) / 2
    v[:, 2] -= (v[:, 2].min() + v[:, 2].max()) / 2
    return v, np.asarray(m.f)


def casca_ideal(pasta):
    """O MELHOR que a escultura por silhuetas consegue com estas mesmas fotos: silhueta perfeita do arquivo certo em cada
    câmera verdadeira. Separa o erro do aluno (câmera, recorte, ajuste) do limite do método (cavidades, vãos fundos).
    Guardada em <pasta>/casca_ideal.stl, já nos eixos do SCAN3D (Y para cima, base em 0, centrada como a verdade)."""
    import cv2
    from scipy import ndimage
    arq = os.path.join(pasta, "casca_ideal.stl")
    if os.path.isfile(arq):
        m = M.ler_stl(arq)
        return np.asarray(m.v, np.float64), np.asarray(m.f)
    gab = json.load(open(os.path.join(pasta, "cameras.json"), encoding="utf-8"))
    m = M.ler_stl(os.path.join(pasta, "verdade.stl"))
    vb, fb = np.asarray(m.v, np.float64), np.asarray(m.f)
    K = np.array(gab["K"])
    W, H = gab["largura_px"], gab["altura_px"]
    mn, mx = vb.min(0), vb.max(0)
    folga = 0.04 * (mx - mn).max()
    g = M.Grade(mn - folga, mx + folga, res=int(np.clip((mx - mn).max() / 0.7, 120, 320)), folga=0.0)
    P = np.stack([a.ravel() for a in g.pontos()], 1)
    dentro = np.ones(len(P), bool)
    # silhueta perfeita = a superfície verdadeira bem densa jogada em cada câmera (o fillPoly com muitos triângulos
    # sobrepostos faz "ou exclusivo" e abre buracos falsos; os pontos não)
    sup, _ = amostrar(vb, fb, 2500000, seed=7)
    for v in gab["vistas"]:
        R, t = np.array(v["R"]), np.array(v["t"])
        c = sup @ R.T + t
        uv = np.round((c[:, :2] / c[:, 2:3]) * [K[0, 0], K[1, 1]] + [K[0, 2], K[1, 2]]).astype(np.int64)
        okp = (uv[:, 0] >= 0) & (uv[:, 1] >= 0) & (uv[:, 0] < W) & (uv[:, 1] < H)
        mask = np.zeros((H, W), np.uint8)
        mask[uv[okp, 1], uv[okp, 0]] = 1
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        q = P @ R.T + t
        z = q[:, 2]
        ok = z > 1e-6
        u = np.round(np.where(ok, K[0, 0] * q[:, 0] / np.where(ok, z, 1) + K[0, 2], -1)).astype(np.int64)
        w = np.round(np.where(ok, K[1, 1] * q[:, 1] / np.where(ok, z, 1) + K[1, 2], -1)).astype(np.int64)
        quadro = ok & (u >= 0) & (w >= 0) & (u < W) & (w < H)
        fora = quadro.copy()
        fora[quadro] = mask[w[quadro], u[quadro]] == 0
        dentro &= ~fora
    vol = dentro.reshape(g.forma)
    den = ndimage.distance_transform_edt(vol)
    fo = ndimage.distance_transform_edt(~vol)
    g.valores = ((fo - den) * g.passo).astype(np.float32)
    malha = M.malha_de_grade(g, suavizar=0, nome="casca_ideal")
    v = np.asarray(malha.v, np.float64)
    off = np.array([(vb[:, 0].min() + vb[:, 0].max()) / 2, vb[:, 2].min(), (-vb[:, 1].max() - vb[:, 1].min()) / 2])
    v = np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1) - off
    malha.v = v.astype(np.float32)
    M.exportar_tudo(malha, pasta, "casca_ideal", formatos=("stl",))
    return v, np.asarray(malha.f)


def visiveis(p, pasta, vv):
    """Só conta a parte do arquivo certo que alguma câmera do professor enxerga (o miolo fechado, o lado de dentro
    da caixa, nenhuma câmera vê e nenhum scanner pode acertar). z-buffer por câmera em quadradinhos de 4 px."""
    gab = json.load(open(os.path.join(pasta, "cameras.json"), encoding="utf-8"))
    m = M.ler_stl(os.path.join(pasta, "verdade.stl"))
    vb = np.asarray(m.v, np.float64)
    # volta para o mundo do Blender (Z para cima): desfaz verdade_em_y
    off = np.array([(vb[:, 0].min() + vb[:, 0].max()) / 2, vb[:, 2].min(), (-vb[:, 1].max() - vb[:, 1].min()) / 2])
    q = p + off
    P = np.stack([q[:, 0], -q[:, 2], q[:, 1]], 1)
    K = np.array(gab["K"])
    W, H = gab["largura_px"], gab["altura_px"]
    tam = float(np.ptp(vv, axis=0).max())
    vis = np.zeros(len(P), bool)
    b = 4
    for v in gab["vistas"]:
        c = P @ np.array(v["R"]).T + np.array(v["t"])
        z = c[:, 2]
        ok = z > 1e-6
        u = np.where(ok, K[0, 0] * c[:, 0] / np.where(ok, z, 1) + K[0, 2], -1)
        w = np.where(ok, K[1, 1] * c[:, 1] / np.where(ok, z, 1) + K[1, 2], -1)
        ui, wi = (u // b).astype(np.int64), (w // b).astype(np.int64)
        ok &= (u >= 0) & (w >= 0) & (u < W) & (w < H)
        zb = np.full((H // b + 1, W // b + 1), np.inf)
        np.minimum.at(zb, (wi[ok], ui[ok]), z[ok])
        vis[ok] |= z[ok] <= zb[wi[ok], ui[ok]] + 0.01 * tam
    return vis


def amostrar(v, f, n=30000, seed=1):
    rng = np.random.default_rng(seed)
    t = v[f]
    cr = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    area = 0.5 * np.linalg.norm(cr, axis=1)
    k = rng.choice(len(f), n, p=area / area.sum())
    r1, r2 = np.sqrt(rng.random(n)), rng.random(n)
    p = (1 - r1)[:, None] * t[k, 0] + (r1 * (1 - r2))[:, None] * t[k, 1] + (r1 * r2)[:, None] * t[k, 2]
    nrm = cr[k] / np.maximum(np.linalg.norm(cr[k], axis=1, keepdims=True), 1e-12)
    return p, nrm


def _rot_y(g):
    a = math.radians(g)
    return np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])


def alinhar(pn, pv):
    """Acha o giro em torno do eixo de cima (o aluno não sabe onde é a frente) e um ajuste fino (ICP rígido, SEM mudar
    a escala: o tamanho é responsabilidade do aluno). Devolve a função que leva pontos do aluno ao professor."""
    from scipy.spatial import cKDTree
    arv = cKDTree(pv)
    sub = pn[np.random.default_rng(2).choice(len(pn), min(4000, len(pn)), replace=False)]
    melhor = None
    for g in range(0, 360, 10):
        R = _rot_y(g)
        d, _ = arv.query(sub @ R.T)
        if melhor is None or d.mean() < melhor[0]:
            melhor = (d.mean(), R)
    R, T = melhor[1], np.zeros(3)
    for _ in range(25):
        q = sub @ R.T + T
        d, i = arv.query(q)
        corte = np.percentile(d, 90)
        ok = d <= corte
        A, B = q[ok], pv[i[ok]]
        ma, mb = A.mean(0), B.mean(0)
        U, _, Vt = np.linalg.svd((B - mb).T @ (A - ma))
        D = np.eye(3)
        if np.linalg.det(U @ Vt) < 0:
            D[2, 2] = -1
        dR = U @ D @ Vt
        R, T = dR @ R, dR @ (T - ma) + mb
    return lambda P: P @ R.T + T


def nota(malha, pasta, cache_verdade={}):
    """O professor corrige: distâncias nos dois sentidos, erro por ÂNGULO e por tipo, planura das faces retas."""
    from scipy.spatial import cKDTree
    if pasta not in cache_verdade:
        vv, fv = verdade_em_y(pasta)
        p, n = amostrar(vv, fv, 150000)
        vis = visiveis(p, pasta, vv)
        p, n = p[vis], n[vis]
        k = np.random.default_rng(4).choice(len(p), min(30000, len(p)), replace=False)
        cache_verdade[pasta] = (vv, fv, p[k], n[k])
    vv, fv, pv, nv = cache_verdade[pasta]
    pn, _ = amostrar(np.asarray(malha.v, np.float64), np.asarray(malha.f), 30000, seed=3)
    leva = alinhar(pn, pv)
    pn = leva(pn)
    altura = float(np.ptp(vv[:, 1]))
    tol = tolerancia_mm(altura)
    arv_n = cKDTree(pn)
    d_falta, _ = arv_n.query(pv)                 # verdade -> aluno: onde faltou (ou o aluno deformou)
    d_sobra, i_s = cKDTree(pv).query(pn)         # aluno -> verdade: onde sobrou
    # sinal do erro em cada ponto da verdade: o aluno está FORA (sobrou, +) ou DENTRO (comeu, -) da superfície
    _, j = arv_n.query(pv)
    sinal = np.sign(((pn[j] - pv) * nv).sum(1))
    erro = d_falta * sinal
    # ângulo: lado para onde a superfície verdadeira aponta
    az = (np.degrees(np.arctan2(nv[:, 0], nv[:, 2])) + 360) % 360       # 0 = frente, 90 = direita, 180 = costas
    lados = {}
    for nome, cond in (("topo", nv[:, 1] > 0.7), ("baixo", nv[:, 1] < -0.7)):
        lados[nome] = cond
    meio = np.abs(nv[:, 1]) <= 0.7
    for k, nome in enumerate(("frente", "frente_dir", "direita", "costas_dir", "costas", "costas_esq", "esquerda", "frente_esq")):
        c = 45.0 * k
        dif = np.abs(((az - c) + 180) % 360 - 180)
        lados[nome] = meio & (dif <= 22.5)
    por_angulo = {}
    for nome, cond in lados.items():
        if cond.sum() < 30:
            continue
        e = erro[cond]
        por_angulo[nome] = dict(dentro_pct=round(100 * float((np.abs(e) <= tol).mean()), 1), media_mm=round(float(np.abs(e).mean()), 2),
                                sobrou_mm=round(float(np.clip(e, 0, None).mean()), 2), comeu_mm=round(float(np.clip(-e, 0, None).mean()), 2))
    # planura: nas regiões que no professor são retas, quanto o aluno ondula (desvio do plano verdadeiro)
    from scan3d import retificar as RT
    class _T:  # noqa: E701
        pass
    t = _T()
    t.v, t.f = vv, fv
    chave = pasta + "|planos"
    if chave not in cache_verdade:
        cache_verdade[chave] = RT.regioes_planas(vv, fv, angulo_graus=5.0, area_min_frac=0.01)
    rot, planos = cache_verdade[chave]
    ondula = []
    for k, (n_, d_, _) in enumerate(planos):
        faces = np.where(rot == k)[0]
        cen = vv[fv[faces]].mean(1)
        perto = np.abs(cen @ n_ - d_) < 1e-6 + 0.5   # (todos estão no plano)
        if not perto.any():
            continue
        lo, hi = cen.min(0) - 0.5, cen.max(0) + 0.5
        sel = np.all((pn >= lo - 2 * tol) & (pn <= hi + 2 * tol), axis=1) & (np.abs(pn @ n_ - d_) < 3 * tol)
        if sel.sum() > 20:
            ondula.append(float(np.std(pn[sel] @ n_ - d_)))
    dentro = float((d_falta <= tol).mean())
    # contra a CASCA IDEAL (o máximo que silhueta alcança com estas fotos) e o TETO (casca ideal contra a verdade)
    chave = pasta + "|casca"
    if chave not in cache_verdade:
        vc, fc = casca_ideal(pasta)
        pc, _ = amostrar(vc, fc, 30000, seed=5)
        dt, _ = cKDTree(pc).query(pv)
        cache_verdade[chave] = (pc, round(100 * float((dt <= tol).mean()), 2))
    pc, teto = cache_verdade[chave]
    dc, _ = arv_n.query(pc)
    return dict(dentro_pct=round(100 * dentro, 2), dentro_casca_ideal_pct=round(100 * float((dc <= tol).mean()), 2), teto_silhueta_pct=teto,
                tolerancia_mm=round(tol, 2), falta_media_mm=round(float(d_falta.mean()), 3),
                sobra_media_mm=round(float(d_sobra.mean()), 3), sobrou_mm=round(float(np.clip(erro, 0, None).mean()), 3),
                comeu_mm=round(float(np.clip(-erro, 0, None).mean()), 3),
                ondulacao_faces_retas_mm=round(float(np.mean(ondula)), 3) if ondula else None, faces_retas_professor=len(planos),
                por_angulo=por_angulo, altura_professor_mm=round(altura, 1))


# ===================================================================== aluno
_CENAS = {}

def _cena(pasta):
    """Câmeras do aluno (fotogrametria) guardadas por caso: o ciclo mexe na escultura sem refazer as câmeras."""
    chave = os.path.realpath(pasta)
    if chave in _CENAS:
        return _CENAS[chave]
    gab = json.load(open(os.path.join(pasta, "cameras.json"), encoding="utf-8"))
    fotos = [dict(caminho=os.path.join(pasta, "fotos", v["arquivo"]), nome=os.path.splitext(v["arquivo"])[0]) for v in gab["vistas"]]
    lista = FG.preparar_entradas(fotos, ())
    cena, rel = FG.achar_cameras(lista, None)
    _CENAS[chave] = cena
    return cena


def aluno_foto(pasta, motor):
    gab = json.load(open(os.path.join(pasta, "cameras.json"), encoding="utf-8"))
    cena = _cena(pasta)
    ant = {k: getattr(FG, k) for k in ("TOLERA", "FOLGA_PX", "SIGMA", "SUAVIZAR", "RETIFICAR", "FECHAR_BURACOS", "RAIOS_LIVRES")}
    try:
        for k in ant:
            setattr(FG, k, motor.get(k, ant[k]))
        malha, rel = FG.reconstruir(cena, {"altura_mm": gab["altura_mm"]}, res=motor.get("res"))
    finally:
        for k, v in ant.items():
            setattr(FG, k, v)
    return malha, dict(com_camera=sum(f.registrada for f in cena.fotos), vistas=len(cena.fotos), grade=rel["grade"])


def aluno_video(pasta, motor):
    from scan3d import escanear as ES
    gab = json.load(open(os.path.join(pasta, "cameras.json"), encoding="utf-8"))
    saida = os.path.join(PASTA, "aluno_video_tmp")
    os.makedirs(saida, exist_ok=True)
    quadros = sorted(os.path.join(pasta, "fotos", a) for a in os.listdir(os.path.join(pasta, "fotos")) if a.endswith(".png"))
    r = ES.escanear(quadros, saida, altura_mm=gab["altura_mm"], n_chaves=int(motor["n_chaves"]), res=int(motor["res"]),
                    simetria=bool(motor["simetria"]), pitch=float(motor["pitch"]))
    malha = r["malha"] if isinstance(r, dict) and "malha" in r else r[0]
    if motor.get("RETIFICAR"):
        from scan3d import retificar as RT
        RT.retificar_planos(malha, **motor["RETIFICAR"])
    return malha, dict(vistas=len(quadros))


def tipo_do_caso(pasta):
    gab = json.load(open(os.path.join(pasta, "cameras.json"), encoding="utf-8"))
    return "foto" if gab.get("textura", True) else "video"


def rodar_aluno(pasta, motor_tipo):
    t0 = time.time()
    tipo = tipo_do_caso(pasta)
    malha, info = (aluno_foto if tipo == "foto" else aluno_video)(pasta, motor_tipo)
    r = nota(malha, pasta)
    r.update(info, segundos=round(time.time() - t0, 1), tipo=tipo)
    return r, malha


# ===================================================================== correção pelo ângulo e pelo tipo do erro
def propor(motor, r, tipo, rng):
    """Olha ONDE e COMO o aluno errou e escolhe um ajuste. 25% das vezes explora ao acaso (para não ficar preso)."""
    m = copy.deepcopy(motor)
    pa = r.get("por_angulo", {})
    pior = min(pa.items(), key=lambda kv: kv[1]["dentro_pct"])[0] if pa else None
    sobrou, comeu = r.get("sobrou_mm", 0), r.get("comeu_mm", 0)
    ond = r.get("ondulacao_faces_retas_mm") or 0
    motivo = []
    explorar = rng.random() < 0.25
    if tipo == "foto":
        if explorar:
            k = rng.choice(["TOLERA", "FOLGA_PX", "SIGMA", "SUAVIZAR", "res", "RETIFICAR", "FECHAR_BURACOS", "RAIOS_LIVRES"])
            motivo.append("explorar " + k)
        elif ond > 0.6 * r["tolerancia_mm"] and (m["RETIFICAR"] is None or rng.random() < 0.6):
            k = "RETIFICAR"
            motivo.append("faces retas onduladas (%.2f mm)" % ond)
        elif sobrou > comeu:
            k = rng.choice(["TOLERA", "FOLGA_PX", "res"])
            motivo.append("sobrou mais que faltou (pior lado: %s)" % pior)
        else:
            k = rng.choice(["TOLERA", "FOLGA_PX", "SIGMA"])
            motivo.append("comeu mais que sobrou (pior lado: %s)" % pior)
        if k == "TOLERA":
            m["TOLERA"] = int(np.clip((m["TOLERA"] or 0) + (rng.choice([-1, 1]) if explorar else (-1 if sobrou > comeu else 1)), 0, 4))
        elif k == "FOLGA_PX":
            m["FOLGA_PX"] = float(np.clip(m["FOLGA_PX"] + (rng.choice([-0.5, 0.5]) if explorar else (-0.5 if sobrou > comeu else 0.5)), -1.5, 4))
        elif k == "SIGMA":
            m["SIGMA"] = float(np.clip(m["SIGMA"] + rng.choice([-0.3, 0.3]), 0.0, 2.5))
        elif k == "FECHAR_BURACOS":
            m["FECHAR_BURACOS"] = not m.get("FECHAR_BURACOS", True)
        elif k == "RAIOS_LIVRES":       # cavar pelos raios: liga/desliga ou mexe na margem e no mínimo de raios
            rl = m.get("RAIOS_LIVRES")
            if rl is None:
                m["RAIOS_LIVRES"] = dict(margem_voxels=float(rng.choice([3.0, 4.0, 6.0])), min_raios=int(rng.choice([3, 4, 6])))
            elif rng.random() < 0.3:
                m["RAIOS_LIVRES"] = None
            else:
                m["RAIOS_LIVRES"] = dict(margem_voxels=float(np.clip(rl["margem_voxels"] + rng.choice([-1.0, 1.0, 2.0]), 1.5, 10)),
                                         min_raios=int(np.clip(rl["min_raios"] + rng.choice([-1, 1, 2]), 2, 12)))
        elif k == "SUAVIZAR":
            m["SUAVIZAR"] = int(np.clip(m["SUAVIZAR"] + rng.choice([-1, 1, 2]), 0, 12))
        elif k == "res":
            m["res"] = int(np.clip(m["res"] + rng.choice([-20, 20, 40]) if explorar else m["res"] + 30, 120, 300))
        else:
            m["RETIFICAR"] = _mexer_retificar(m["RETIFICAR"], rng)
    else:
        if explorar:
            k = rng.choice(["n_chaves", "res", "simetria", "pitch", "RETIFICAR"])
            motivo.append("explorar " + k)
        elif ond > 0.6 * r["tolerancia_mm"] and (m["RETIFICAR"] is None or rng.random() < 0.6):
            k = "RETIFICAR"
            motivo.append("faces retas onduladas (%.2f mm)" % ond)
        elif pior in ("topo", "baixo"):
            k = "pitch"
            motivo.append("errou mais em %s: ângulo de cima da câmera" % pior)
        elif sobrou > comeu:
            k = rng.choice(["n_chaves", "res"])
            motivo.append("sobrou mais que faltou (pior lado: %s)" % pior)
        else:
            k = rng.choice(["simetria", "res"])
            motivo.append("comeu mais que sobrou (pior lado: %s)" % pior)
        if k == "n_chaves":
            m["n_chaves"] = int(np.clip(m["n_chaves"] + rng.choice([-4, 4, 8]), 6, 48))
        elif k == "res":
            m["res"] = int(np.clip(m["res"] + rng.choice([-16, 16, 32]), 80, 256))
        elif k == "simetria":
            m["simetria"] = not m["simetria"]
        elif k == "pitch":
            m["pitch"] = float(np.clip(m["pitch"] + rng.choice([-5, -2.5, 2.5, 5]), 0, 45))
        else:
            m["RETIFICAR"] = _mexer_retificar(m["RETIFICAR"], rng)
    return m, "; ".join(motivo) + " -> mexi em " + k


def _mexer_retificar(rt, rng):
    if rt is None:
        return dict(RETIF_PADRAO)
    rt = dict(rt)
    k = rng.choice(["angulo_graus", "area_min_frac", "forca", "prender", "desligar"])
    if k == "desligar":
        return None
    if k == "angulo_graus":
        rt[k] = float(np.clip(rt[k] + rng.choice([-3, 3]), 4, 25))
    elif k == "area_min_frac":
        rt[k] = float(np.clip(rt[k] * rng.choice([0.5, 2.0]), 0.0005, 0.05))
    elif k == "forca":
        rt[k] = float(np.clip(rt[k] + rng.choice([-0.25, 0.25]), 0.25, 1.0))
    else:
        rt[k] = float(np.clip(rt[k] * rng.choice([0.3, 3.0]), 0.001, 2.0))
    return rt


# ===================================================================== laço
def carregar_estado(casos):
    if os.path.isfile(ESTADO):
        e = json.load(open(ESTADO, encoding="utf-8"))
    else:
        e = dict(criado=time.strftime("%Y-%m-%d %H:%M"), motor=copy.deepcopy(MOTOR_INICIAL), notas={}, ciclos=0, aceitos=0,
                 meta_pct=100.0, origem="fora do Nerael: laço professor/aluno do SCAN3D (Claude, infraestrutura)")
    for c in casos:
        e["notas"].setdefault(os.path.basename(c), None)
    return e


def salvar_estado(e):
    tmp = ESTADO + ".tmp"
    json.dump(e, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, ESTADO)


def registrar(linha):
    with open(HIST, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(linha, ensure_ascii=False) + "\n")


def gep(caso, r, aceito, motivo):
    try:
        from scan3d import aprendizado as AP
        AP.registrar_rodada("professor_aluno_" + caso, r["dentro_pct"] / 100.0,
                            [dict(nome="lado_" + k, frase="%s: %.0f%% dentro, sobrou %.2f, comeu %.2f mm" % (k, v["dentro_pct"], v["sobrou_mm"], v["comeu_mm"]))
                             for k, v in sorted(r.get("por_angulo", {}).items(), key=lambda kv: kv[1]["dentro_pct"])[:5]]
                            + [dict(nome="ajuste", frase=("ACEITO " if aceito else "recusado ") + motivo)])
    except Exception:
        pass


def ciclo(e, casos, rng, log):
    validos = [c for c in casos if os.path.isfile(os.path.join(c, "cameras.json"))]
    if not validos:
        raise SystemExit("nenhum caso do professor pronto (falta gerar com gabarito_professor_blender.py)")
    pendentes = [c for c in validos if e["notas"].get(os.path.basename(c)) is None]
    caso = rng.choice(pendentes or validos)
    nome = os.path.basename(caso)
    tipo = tipo_do_caso(caso)
    if e["notas"].get(nome) is None:              # 1ª vez: nota do motor atual
        r, _ = rodar_aluno(caso, e["motor"][tipo])
        e["notas"][nome] = r
        log("[%s] nota inicial %.1f%% (tolerância %.1f mm)" % (nome, r["dentro_pct"], r["tolerancia_mm"]))
        registrar(dict(t=time.strftime("%Y-%m-%d %H:%M:%S"), caso=nome, tipo=tipo, inicial=True, nota=r, motor=e["motor"][tipo]))
        return
    atual = e["notas"][nome]
    cand, motivo = propor(e["motor"][tipo], atual, tipo, rng)
    if cand == e["motor"][tipo]:
        return
    r, malha = rodar_aluno(caso, cand)
    # só fica o que sobe: tem de subir neste caso e não pode descer nos outros casos do mesmo tipo
    sobe = r["dentro_pct"] > atual["dentro_pct"] + 0.05 or (abs(r["dentro_pct"] - atual["dentro_pct"]) <= 0.05 and
                                                            (r["falta_media_mm"] + r["sobra_media_mm"]) < (atual["falta_media_mm"] + atual["sobra_media_mm"]) - 0.02)
    sobe = sobe and sem_regressao(atual, r)
    outros = {}
    if sobe:
        for c in validos:
            n2 = os.path.basename(c)
            if c == caso or tipo_do_caso(c) != tipo or e["notas"].get(n2) is None:
                continue
            r2, _ = rodar_aluno(c, cand)
            outros[n2] = r2
            if not sem_regressao(e["notas"][n2], r2):
                sobe = False
                motivo += "; recusado: piorou %s (%.1f -> %.1f%%)" % (n2, e["notas"][n2]["dentro_pct"], r2["dentro_pct"])
                break
    e["ciclos"] += 1
    if sobe:
        e["motor"][tipo] = cand
        e["notas"][nome] = r
        e["notas"].update(outros)
        e["aceitos"] += 1
        os.makedirs(os.path.join(PASTA, "melhor"), exist_ok=True)
        M.exportar_tudo(malha, os.path.join(PASTA, "melhor"), nome, formatos=("stl", "json"))
    log("[%s] %s: %.1f%% -> %.1f%% %s" % (nome, motivo, atual["dentro_pct"], r["dentro_pct"], "ACEITO" if sobe else "recusado"))
    registrar(dict(t=time.strftime("%Y-%m-%d %H:%M:%S"), caso=nome, tipo=tipo, motivo=motivo, antes=atual["dentro_pct"], depois=r["dentro_pct"],
                   aceito=sobe, motor=cand, por_angulo=r.get("por_angulo"), ondulacao=r.get("ondulacao_faces_retas_mm")))
    gep(nome, r, sobe, motivo)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ciclos", type=int, default=10)
    ap.add_argument("--minutos", type=float, default=0)
    ap.add_argument("--casos", default="")
    ap.add_argument("--relatorio", action="store_true")
    ap.add_argument("--semente", type=int, default=None)
    a = ap.parse_args()
    os.makedirs(PASTA, exist_ok=True)
    casos = [c for c in a.casos.split(";") if c] or CASOS_PADRAO
    if len({os.path.basename(c) for c in casos}) != len(casos):
        ap.error("os casos precisam ter nomes únicos")
    e = carregar_estado(casos)
    if a.relatorio:
        print(json.dumps(dict(ciclos=e["ciclos"], aceitos=e["aceitos"], motor=e["motor"],
                              notas={k: (v or {}).get("dentro_pct") for k, v in e["notas"].items()}), ensure_ascii=False, indent=1))
        return
    rng = random.Random(a.semente if a.semente is not None else time.time())
    log = lambda s: print(time.strftime("%H:%M:%S"), s, flush=True)   # noqa: E731
    t0 = time.time()
    for _ in range(a.ciclos):
        if os.path.isfile(PARAR):
            log("PARAR.txt encontrado: parei com calma")
            break
        if a.minutos and time.time() - t0 > 60 * a.minutos:
            break
        try:
            ciclo(e, casos, rng, log)
        except SystemExit:
            raise
        except Exception as ex:
            log("erro no ciclo: %s" % ex)
            registrar(dict(t=time.strftime("%Y-%m-%d %H:%M:%S"), erro=str(ex), rastro=traceback.format_exc()[-1500:]))
        salvar_estado(e)
        if meta_atingida(e["notas"], [os.path.basename(c) for c in casos], e.get("meta_pct", 100.0)) and all(os.path.isfile(os.path.join(c, "cameras.json")) for c in casos):
            open(os.path.join(PASTA, "META_ALCANCADA.txt"), "w", encoding="utf-8").write(time.strftime("%Y-%m-%d %H:%M"))
            log("META alcançada em todos os casos")
            break
    salvar_estado(e)


if __name__ == "__main__":
    main()

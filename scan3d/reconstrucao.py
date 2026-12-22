# -*- coding: utf-8 -*-
"""SCAN3D — REPRODUÇÃO 3D a partir de 1 ou mais fotos (ângulos), ESPELHANDO os lados.

Escrito pelo Claude em 17/11/2026 (infraestrutura). Sem modelo baixado. Três ideias clássicas juntas:
  1. CASCA VISUAL (escultura por silhuetas): cada foto com o seu ângulo tira da pedra tudo o que cai fora da silhueta;
  2. ESPELHO: robô é simétrico esquerda/direita; uma foto de 3/4 pela esquerda vale também como foto de 3/4 pela
     direita com a imagem espelhada (vista virtual). No fim o volume é forçado a ser simétrico;
  3. INFLAR (quando falta ângulo): com uma foto só, a profundidade vem do "inflar" do Paint 3D (mais grosso no meio).
Cada foto tem câmera fraca-perspectiva (yaw, pitch, escala, centro). Escala e centro são ajustados sozinhos para
cada foto bater com as outras (deixa-uma-de-fora); yaw também, se vier marcado como aproximado.
Cores: cada ponto da superfície pega a cor da foto que o vê mais de frente (sem estar escondido).
"""
import json
import math
import os
import time

import cv2
import numpy as np
from scipy import ndimage

from . import modelagem as M
from .render import matriz_vista

RES_MAX = 200
# parâmetros que o laço de críticos aprende (só ficam se subirem a nota da banca); sem arquivo = valores de fábrica
ARQ_PARAMS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "DADOS", "parametros_aprendidos.json")
FABRICA = dict(folga_px=0.75, sigma=0.8, perfil_inflar=0.5, profundidade_rel=0.7, suavizar=3, campo_continuo=False, escala_por_caixa=False)
_P = dict(FABRICA)


def parametros():
    p = dict(FABRICA)
    try:
        with open(ARQ_PARAMS, encoding="utf-8") as fh:
            p.update({k: v for k, v in json.load(fh).get("parametros", {}).items() if k in FABRICA})
    except Exception:
        pass
    return p


class Vista:
    def __init__(self, mascara, imagem=None, yaw=0.0, pitch=0.0, yaw_aproximado=False, nome="vista", espelho=False, foco_px=None):
        m = (np.asarray(mascara) > 0).astype(np.uint8)
        if m.ndim != 2 or m.sum() < 20:
            raise ValueError("vista '%s' sem silhueta (máscara vazia)" % nome)
        self.mascara = m
        self.imagem = imagem
        self.yaw, self.pitch = float(yaw), float(pitch)
        self.yaw_aproximado = bool(yaw_aproximado)
        self.nome = nome
        self.espelho = espelho
        # (18/11) câmera com PERSPECTIVA: foco em px (dos pontos de fuga, do campo de visão do celular ou informado).
        # None = câmera "fraca" (sem perspectiva), como antes.
        self.foco_px = float(foco_px) if foco_px else None
        ys, xs = np.nonzero(m)
        self.caixa = [xs.min(), ys.min(), xs.max() - xs.min() + 1, ys.max() - ys.min() + 1]
        self.s = 1.0
        self.cu = xs.min() + self.caixa[2] / 2.0
        self.cv = ys.min() + self.caixa[3] / 2.0
        self.dt_fora = None

    def espelhada(self):
        """Vista virtual do outro lado (simetria esquerda/direita): yaw -> -yaw e imagem espelhada."""
        v = Vista(self.mascara[:, ::-1].copy(), None if self.imagem is None else self.imagem[:, ::-1].copy(),
                  -self.yaw, self.pitch, self.yaw_aproximado, self.nome + "_espelho", True, self.foco_px)
        W = self.mascara.shape[1]
        v.s, v.cu, v.cv = self.s, W - self.cu, self.cv
        return v

    def projetar(self, P):
        R = matriz_vista(self.yaw, self.pitch).astype(np.float32)
        q = P @ R.T
        if self.foco_px:
            D = self.foco_px / max(self.s, 1e-9)                 # distância da câmera ao centro do objeto (mm)
            fator = D / np.maximum(D - q[:, 2], 0.05 * D)       # o que está mais perto da câmera aparece maior
            u = self.s * q[:, 0] * fator + self.cu
            v = -self.s * q[:, 1] * fator + self.cv
        else:
            u = self.s * q[:, 0] + self.cu
            v = -self.s * q[:, 1] + self.cv
        return u, v, q[:, 2]


def _dentro(vista, P, folga_px=0.0):
    """Ponto cai dentro da silhueta? (com folga em px para não comer borda por arredondamento)"""
    u, v, _ = vista.projetar(P)
    H, W = vista.mascara.shape
    ui, vi = np.round(u).astype(np.int64), np.round(v).astype(np.int64)
    ok = (ui >= 0) & (vi >= 0) & (ui < W) & (vi < H)
    r = np.zeros(len(P), bool)
    if folga_px > 0:
        if vista.dt_fora is None:
            vista.dt_fora = cv2.distanceTransform((1 - vista.mascara).astype(np.uint8), cv2.DIST_L2, 3)
        r[ok] = vista.dt_fora[vi[ok], ui[ok]] <= folga_px
    else:
        r[ok] = vista.mascara[vi[ok], ui[ok]] > 0
    return r


def _projetar_volume(vista, P_ocup, passo_mm):
    """Silhueta do volume atual vista pela câmera da vista (para conferir e ajustar)."""
    H, W = vista.mascara.shape
    u, v, _ = vista.projetar(P_ocup)
    ui, vi = np.round(u).astype(np.int64), np.round(v).astype(np.int64)
    ok = (ui >= 0) & (vi >= 0) & (ui < W) & (vi < H)
    out = np.zeros((H, W), np.uint8)
    out[vi[ok], ui[ok]] = 1
    k = max(1, int(math.ceil(vista.s * passo_mm * 1.2)))
    if k > 1:
        out = cv2.dilate(out, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k | 1, k | 1)))
    return out


def _iou(a, b):
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 0.0


def reconstruir(vistas, altura_mm=100.0, res=112, simetria=True, profundidade_rel=None, perfil_inflar=None,
                ajustar=True, cores=True, suavizar=None, nome="reconstrucao", ao_progredir=None, params=None, camera_unica=False, fechar_costas=False, campo_continuo=None, modelo_proxima_vista=None):
    """vistas: lista de Vista. altura_mm: altura real do objeto (escala). profundidade_rel: profundidade/largura para
    inflar quando só há um ângulo (None = 0,7). Devolve (Malha, relatório)."""
    t0 = time.time()
    pa = parametros()
    pa.update({k: v for k, v in (params or {}).items() if k in FABRICA and v is not None})
    if campo_continuo is None:
        campo_continuo = bool(pa.get("campo_continuo", False))
    _P.update(pa)
    perfil_inflar = pa["perfil_inflar"] if perfil_inflar is None else perfil_inflar
    profundidade_rel = pa["profundidade_rel"] if profundidade_rel is None else profundidade_rel
    suavizar = int(pa["suavizar"]) if suavizar is None else suavizar
    if not vistas:
        raise ValueError("nenhuma vista")
    if len(vistas) > 64:
        raise ValueError("vistas demais (máx. 64)")
    res = int(max(24, min(RES_MAX, res)))
    altura_mm = float(altura_mm)
    if not (1e-2 < altura_mm < 1e5):
        raise ValueError("altura_mm fora do razoável")
    # escala inicial: altura da silhueta ~ altura do objeto (corrigida pela inclinação)
    larg_est = []
    for v in vistas:
        c = math.cos(math.radians(v.pitch))
        if not getattr(v, "camera_conhecida", False):
            v.s = v.caixa[3] / (altura_mm * max(0.3, c) + 0.5 * altura_mm * abs(math.sin(math.radians(v.pitch))))
        larg_est.append(v.caixa[2] / v.s)
    lado = 1.35 * max(altura_mm, max(larg_est))
    g = M.Grade([-lado / 2] * 3, [lado / 2] * 3, res=res, folga=0.0)
    X, Y, Z = g.pontos()
    P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1).astype(np.float32)
    del X, Y, Z
    todas = list(vistas)
    if simetria:
        todas += [v.espelhada() for v in vistas if 8 < abs(v.yaw) % 360 < 172 or 188 < abs(v.yaw) % 360 < 352]
    rel = dict(parametros=dict(pa), vistas=len(vistas), vistas_virtuais_espelho=len(todas) - len(vistas), res=list(g.forma), passo_mm=round(g.passo, 3))

    # quantos ângulos diferentes existem? (perto um do outro não ajuda a profundidade)
    # só as fotos DE VERDADE contam como ângulos (a vista espelhada não dá profundidade nova sozinha)
    yaws = sorted(set(round((v.yaw % 180) / 25.0) % 7 for v in vistas))
    so_um_angulo = len(yaws) <= 1
    occ = np.ones(len(P), bool)
    for v in todas:
        occ &= _dentro(v, P, folga_px=_P["folga_px"])
    if so_um_angulo:
        occ &= _inflar(vistas[0], P, profundidade_rel, perfil_inflar)
        rel["inflado"] = True
    if ajustar and len(todas) >= 2 and not so_um_angulo:
        occ = (_ajustar_camera_unica(todas, P, g, altura_mm, ao_progredir) if camera_unica
               else _ajustar_cameras(todas, P, g, altura_mm, ao_progredir))
    # (18/11) ARCO CURTO: se as fotos só cobrem a frente (menos de ~150° somando o espelho), as costas ficam soltas
    # (a escultura só corta pelos lados). Fecha as costas com a profundidade medida nas fotos mais de lado — é uma
    # HIPÓTESE (fica marcada como inferida/desconhecida na evidência, porque nenhuma foto viu as costas).
    # DESLIGADO por padrão: no teste de 18/11 melhorou a profundidade mas baixou a silhueta em ângulos novos (EMO 57,6->53,
    # Loona 83,5->74,5). Regra "só fica o que sobe": fica como opção (fechar_costas=True), não como padrão.
    if fechar_costas and not so_um_angulo and occ.any():
        angs = [((v.yaw + 180) % 360) - 180 for v in vistas]
        if max(abs(a) for a in angs) < 75:
            frente = min(vistas, key=lambda v: abs(((v.yaw + 180) % 360) - 180))
            W = frente.caixa[2] / frente.s
            Ds = []
            for v in vistas:
                a = math.radians(abs(((v.yaw + 180) % 360) - 180))
                if a > math.radians(20):
                    Ds.append(max(0.0, (v.caixa[2] / v.s - W * math.cos(a)) / math.sin(a)))
            if Ds:
                D = float(np.median(Ds))
                zc = P[occ][:, 2]
                frente_z = float(np.percentile(zc, 99))
                occ &= P[:, 2] >= frente_z - D
                rel["costas_fechadas_pela_profundidade_dos_lados_mm"] = round(D, 1)
    vol = occ.reshape(g.forma)
    if simetria:
        vol &= vol[::-1, :, :]
    vol = _maior_pedaco(vol)
    # conferência: cada foto contra a silhueta do volume final
    Pocc = P[vol.ravel()]
    rel["conferencia"] = []
    for v in vistas:
        s = _projetar_volume(v, Pocc, g.passo) if len(Pocc) else np.zeros_like(v.mascara)
        rel["conferencia"].append(dict(vista=v.nome, yaw=round(v.yaw, 1), pitch=round(v.pitch, 1), iou_pct=round(100 * _iou(s > 0, v.mascara > 0), 1)))
    if modelo_proxima_vista is not None:
        from .vista_aprendida import recomendar
        try:
            if simetria or so_um_angulo:
                rel["proxima_vista"]={"estado":"abstencao","motivo":"Use duas vistas reais distintas sem simetria."}
            else:
                rel["proxima_vista"]=recomendar(Pocc,vistas,modelo_proxima_vista)
        except (ValueError, OSError, TypeError, KeyError) as e:
            rel["proxima_vista"]={"estado":"abstencao","motivo":"Modelo/sinais do laboratório indisponíveis","tipo":type(e).__name__}
    # campo de distância a partir do volume -> malha fechada
    if vol.sum() == 0:
        raise ValueError("as fotos não concordam entre si (o volume sumiu): confira os ângulos")
    if campo_continuo:
        # (25/11) CAMPO CONTÍNUO: em vez de cubinhos dentro/fora (que dão a superfície em degraus), cada foto dá a
        # distância (em mm) até a borda da silhueta dela; o objeto é onde TODAS dizem "dentro" (o maior dos valores).
        # A borda sai lisa, na posição certa entre os pontos da grade. Os mesmos cortes (inflar, espelho) entram como campo.
        F = _campo_silhuetas(todas, P)
        if rel.get("inflado"):
            F = np.maximum(F, _campo_inflar(vistas[0], P, profundidade_rel, perfil_inflar))
        F = F.reshape(g.forma)
        if simetria:
            F = np.maximum(F, F[::-1, :, :])
        F = np.where(vol, F, np.maximum(F, 0.5 * g.passo))     # fora do pedaço principal continua fora
        g.valores = F.astype(np.float32)
        if float(_P["sigma"]) > 0.9:
            g.valores = ndimage.gaussian_filter(g.valores, float(_P["sigma"]) - 0.9)
    else:
        den = ndimage.distance_transform_edt(vol)
        fora = ndimage.distance_transform_edt(~vol)
        g.valores = ((fora - den) * g.passo).astype(np.float32)
        g.valores = ndimage.gaussian_filter(g.valores, float(_P["sigma"]))
    malha = M.malha_de_grade(g, suavizar=suavizar, nome=nome)
    if cores and len(malha.v):
        malha.cores, rel["cor_cobertura_pct"] = colorir(malha, todas)
    rel["malha"] = malha.resumo()
    rel["evidencia"] = resumo_evidencia(malha)
    rel["medidas"] = medidas_com_incerteza(malha, g.passo, rel["conferencia"], altura_mm)
    rel["segundos"] = round(time.time() - t0, 2)
    return malha, rel


ROTULOS_EVIDENCIA = {0: "observado", 1: "inferido (simetria)", 2: "desconhecido"}
CORES_EVIDENCIA = {0: (70, 170, 90), 1: (230, 170, 60), 2: (210, 80, 80)}


def resumo_evidencia(malha):
    """% da superfície (por área) observada, inferida e desconhecida."""
    ev = getattr(malha, "evidencia", None)
    if ev is None or not len(malha.f):
        return dict(observado_pct=None, inferido_pct=None, desconhecido_pct=None, aviso="sem fotos coloridas: evidência não medida")
    _, area = malha.normais_faces()
    ef = ev[malha.f].max(1)                     # o triângulo vale o pior dos seus 3 pontos
    tot = float(area.sum()) or 1.0
    return {ROTULOS_EVIDENCIA[k].split(" ")[0] + "_pct": round(100 * float(area[ef == k].sum()) / tot, 1) for k in (0, 1, 2)}


def malha_evidencia(malha):
    """Cópia da malha pintada por evidência (verde observado, laranja inferido, vermelho desconhecido)."""
    ev = getattr(malha, "evidencia", None)
    m = M.Malha(malha.v, malha.f, nome=malha.nome + "_evidencia")
    if ev is not None:
        m.cores = np.array([CORES_EVIDENCIA[int(k)] for k in ev], np.uint8)
    return m


def medidas_com_incerteza(malha, passo, conferencia, altura_mm):
    """Largura, altura e profundidade em mm com incerteza (METRIA simples): meio voxel + erro de silhueta das fotos.
    A altura é a referência dada (não é medida: é a escala)."""
    if not len(malha.v):
        return {}
    tam = np.ptp(malha.v, axis=0)
    ious = [c["iou_pct"] for c in conferencia] or [0]
    erro_sil = (100 - float(np.mean(ious))) / 100.0
    inc = np.sqrt((passo / 2) ** 2 + (erro_sil * tam / 2) ** 2)
    return dict(largura_mm=round(float(tam[0]), 1), largura_incerteza_mm=round(float(inc[0]), 1),
                altura_mm=round(float(tam[1]), 1), altura_referencia_mm=round(float(altura_mm), 1),
                profundidade_mm=round(float(tam[2]), 1), profundidade_incerteza_mm=round(float(inc[2]), 1),
                observacao="altura = escala informada; largura e profundidade = medidas pela reconstrução")


def _campo_silhuetas(todas, P):
    """Distância (mm, positiva fora) de cada ponto até a silhueta, a pior entre todas as fotos (casca visual contínua)."""
    from .modelagem import _amostrar2d
    F = np.full(len(P), -1e3, np.float32)
    for v in todas:
        if getattr(v, "_sd", None) is None:
            m = v.mascara.astype(np.uint8)
            den = cv2.distanceTransform(m, cv2.DIST_L2, 5)
            fora = cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)
            v._sd = (fora - den).astype(np.float32)
        u, vv, _ = v.projetar(P)
        d = _amostrar2d(v._sd, u, vv)
        d = np.where(d >= 1e3, 1e3, (d - float(_P["folga_px"])) / max(v.s, 1e-9))
        F = np.maximum(F, d.astype(np.float32))
    return F


def _campo_inflar(v, P, profundidade_rel, perfil):
    """O inflar (uma foto só) como campo: |profundidade| − meia espessura naquele ponto da silhueta."""
    from .modelagem import _amostrar2d
    m = v.mascara
    dt = cv2.distanceTransform(m, cv2.DIST_L2, 5)
    dmax = float(dt.max()) or 1.0
    prof = (profundidade_rel if profundidade_rel else 0.7) * v.caixa[2] / v.s
    meia = ((np.clip(dt / dmax, 0, 1) ** perfil) * prof / 2.0).astype(np.float32)
    u, vv, z = v.projetar(P)
    mm = _amostrar2d(meia, u, vv)
    mm = np.where(mm >= 1e3, 0, mm)
    return (np.abs(z) - mm).astype(np.float32)


def _inflar(v, P, profundidade_rel, perfil):
    """Uma foto só: profundidade (na direção da câmera) = mais grossa no meio da silhueta."""
    m = v.mascara
    dt = cv2.distanceTransform(m, cv2.DIST_L2, 5)
    dmax = float(dt.max()) or 1.0
    prof = (profundidade_rel if profundidade_rel else 0.7) * v.caixa[2] / v.s     # mm
    meia = (np.clip(dt / dmax, 0, 1) ** perfil) * prof / 2.0
    u, vv, z = v.projetar(P)
    H, W = m.shape
    ui, vi = np.clip(np.round(u).astype(np.int64), 0, W - 1), np.clip(np.round(vv).astype(np.int64), 0, H - 1)
    return np.abs(z) <= meia[vi, ui] + 1e-6


def _irmas(v, todas):
    """Vista espelho de v (se existir)."""
    return [w for w in todas if w.espelho and w.nome == v.nome + "_espelho"]


def _seguir_espelho(v, todas):
    for w in _irmas(v, todas):
        W = v.mascara.shape[1]
        w.s, w.cu, w.cv, w.yaw, w.pitch = v.s, W - v.cu, v.cv, -v.yaw, v.pitch


def _carvar(todas, P, exceto=None):
    occ = np.ones(len(P), bool)
    for w in todas:
        if exceto is not None and (w is exceto or w in _irmas(exceto, todas)):
            continue
        occ &= _dentro(w, P, folga_px=_P["folga_px"])
    return occ


def _ajustar_cameras(todas, P, g, altura_mm, ao_progredir=None):
    """Ponto fixo: (1) cada foto mede a casca das OUTRAS projetada nela e corrige escala e centro pelo tamanho e pelo
    meio da silhueta; (2) a altura do volume é presa na altura real; (3) refino fino por IoU. Devolve a ocupação final."""
    reais = [v for v in todas if not v.espelho]
    por_caixa = bool(_P.get("escala_por_caixa", False)) and len(reais) >= 2   # 25/11: banca 0,47 x 0,59 -> desligado
    if por_caixa:
        _escalas_por_caixa(reais, altura_mm)
        for v in reais:
            _seguir_espelho(v, todas)
    for volta in range(5):
        for v in reais:
            outros = _carvar(todas, P, exceto=v)
            if outros.sum() < 10:
                continue
            u, vv, _ = v.projetar(P[outros])
            pu, pv = np.ptp(u) + 1e-6, np.ptp(vv) + 1e-6
            x, y, w, h = v.caixa
            if not por_caixa:
                f = h / pv                                          # a altura é comum a todas as fotos (eixo Y)
                f = float(np.clip(f, 0.5, 2.0)) ** 0.7              # amortecido
                v.s *= f
            u, vv, _ = v.projetar(P[outros])
            v.cu += (x + w / 2.0) - (u.min() + u.max()) / 2.0
            v.cv += (y + h / 2.0) - (vv.min() + vv.max()) / 2.0
            _seguir_espelho(v, todas)
        occ = _carvar(todas, P)
        if occ.sum() > 10:
            alt = float(np.ptp(P[occ][:, 1])) + g.passo
            k = alt / altura_mm                                     # volume mais alto que o real -> escala maior
            for v in reais:
                v.s *= k ** 0.8
                _seguir_espelho(v, todas)
        if ao_progredir:
            ao_progredir("ajuste das câmeras, volta %d" % (volta + 1))
    for v in reais:                                              # refino fino por IoU
        outros = _carvar(todas, P, exceto=v)
        if outros.sum() >= 10:
            _ajustar_vista(v, P[outros], g.passo, passos=(0.02, 0.007))
            _seguir_espelho(v, todas)
    return _carvar(todas, P)


def _escalas_por_caixa(reais, altura_mm, voltas=30):
    """(25/11) Escala de cada foto pelo modelo da CAIXA que envolve o robô (largura Wx, profundidade Dz, altura H):
    na foto com ângulo θ e inclinação φ, a silhueta mede  largura = s(|cosθ|·Wx + |senθ|·Dz)  e
    altura = s(H·cosφ + (|cosθ|·Dz + |senθ|·Wx)·senφ). Resolve s de cada foto, Wx e Dz juntos (mínimos quadrados).
    Antes a escala vinha da casca das outras fotos, que fica comprida na direção da câmera e encolhia a foto de lado (16%)."""
    H = float(altura_mm)
    Wx = Dz = 0.7 * H
    for _ in range(voltas):
        for v in reais:
            th, ph = math.radians(v.yaw), math.radians(v.pitch)
            prof = abs(math.cos(th)) * Dz + abs(math.sin(th)) * Wx
            v.s = v.caixa[3] / max(1e-6, H * math.cos(ph) + prof * abs(math.sin(ph)))
        A = np.array([[abs(math.cos(math.radians(v.yaw))), abs(math.sin(math.radians(v.yaw)))] for v in reais])
        b = np.array([v.caixa[2] / v.s for v in reais])
        sol, *_ = np.linalg.lstsq(A, b, rcond=None)
        Wx, Dz = float(max(1e-3, sol[0])), float(max(1e-3, sol[1]))
    return Wx, Dz


def _ajustar_camera_unica(todas, P, g, altura_mm, ao_progredir=None):
    """Vídeo com câmera parada e robô girando (ou câmera girando a distância fixa): a escala e o ponto do eixo de giro
    na imagem são OS MESMOS em todos os quadros. Só 3 números para todas as fotos (escala, x e y do eixo), achados
    pelo que deixa o volume mais coerente com todas as silhuetas (média da IoU). Muito mais firme que ajustar foto a foto."""
    reais = [v for v in todas if not v.espelho]
    frente = min(reais, key=lambda v: abs(((v.yaw + 180) % 360) - 180))
    from .linhas import eixo_de_simetria
    eixo = eixo_de_simetria(frente.mascara, max_inclinacao=4, passo=2.0)
    s0 = float(np.median([v.s for v in reais]))
    cu0 = float(eixo["x"]) if eixo.get("x") is not None and eixo["nota"] > 0.8 else float(np.median([v.cu for v in reais]))
    cv0 = float(np.median([v.cv for v in reais]))
    W = frente.mascara.shape[1]
    larg = float(np.median([v.caixa[2] for v in reais]))
    alt = float(np.median([v.caixa[3] for v in reais]))

    def aplicar(s, cu, cv):
        for v in todas:
            v.s, v.cv = s, cv
            v.cu = (v.mascara.shape[1] - cu) if v.espelho else cu

    def nota(s, cu, cv):
        aplicar(s, cu, cv)
        occ = _carvar(todas, P)
        if occ.sum() < 10:
            return 0.0, occ
        Po = P[occ]
        return float(np.mean([_iou(_projetar_volume(v, Po, g.passo) > 0, v.mascara > 0) for v in reais])), occ

    melhor = (nota(s0, cu0, cv0)[0], s0, cu0, cv0)
    for passo in (0.06, 0.025, 0.01):
        mudou = True
        while mudou:
            mudou = False
            for ds, du, dv in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                c = (melhor[1] * (1 + ds * passo), melhor[2] + du * passo * larg, melhor[3] + dv * passo * alt)
                n = nota(*c)[0]
                if n > melhor[0] + 1e-4:
                    melhor = (n,) + c
                    mudou = True
        if ao_progredir:
            ao_progredir("câmera única: IoU média %.3f (passo %.3f)" % (melhor[0], passo))
    # altura presa na real (escala absoluta): o volume tem de medir altura_mm
    _, occ = nota(*melhor[1:])
    if occ.sum() > 10:
        k = (float(np.ptp(P[occ][:, 1])) + g.passo) / altura_mm
        aplicar(melhor[1] * k, melhor[2], melhor[3])
        occ = _carvar(todas, P)
    return occ


def _ajustar_vista(v, P_outros, passo, passos=(0.06, 0.02)):
    """Escala, centro (e yaw, se aproximado) desta foto para bater com o volume das outras."""
    alvo = v.mascara > 0
    melhor = (_iou(_projetar_volume(v, P_outros, passo) > 0, alvo), v.s, v.cu, v.cv, v.yaw)
    for passo_rel in passos:
        for ds in (-1, 0, 1):
            for du in (-1, 0, 1):
                for dv in (-1, 0, 1):
                    for dy in ((-1, 0, 1) if v.yaw_aproximado else (0,)):
                        v.s = melhor[1] * (1 + ds * passo_rel)
                        v.cu = melhor[2] + du * passo_rel * v.caixa[2]
                        v.cv = melhor[3] + dv * passo_rel * v.caixa[3]
                        v.yaw = melhor[4] + dy * passo_rel * 80
                        n = _iou(_projetar_volume(v, P_outros, passo) > 0, alvo)
                        if n > melhor[0] + 1e-4:
                            melhor = (n, v.s, v.cu, v.cv, v.yaw)
    _, v.s, v.cu, v.cv, v.yaw = melhor


def _maior_pedaco(vol):
    lab, n = ndimage.label(vol)
    if n <= 1:
        return vol
    tam = ndimage.sum(vol, lab, range(1, n + 1))
    k = 1 + int(np.argmax(tam))
    keep = lab == k
    for i, t in enumerate(tam, 1):          # pedaços grandes separados (braço solto) ficam
        if i != k and t > 0.08 * tam.max():
            keep |= lab == i
    return keep


def colorir(malha, vistas):
    """Cor por vértice: média das fotos que veem o ponto de frente e sem estar escondido (teste de profundidade)."""
    from scipy.spatial import cKDTree
    n = malha.normais_vertices()
    acum = np.zeros((len(malha.v), 3), np.float64)
    peso = np.zeros(len(malha.v), np.float64)
    visto_real = np.zeros(len(malha.v), np.int32)
    visto_espelho = np.zeros(len(malha.v), np.int32)
    for v in vistas:
        R = matriz_vista(v.yaw, v.pitch)
        frente = (n @ R.T)[:, 2]
        u, vv, z = v.projetar(malha.v.astype(np.float32))
        H, W = v.mascara.shape
        ui, vi = np.round(u).astype(np.int64), np.round(vv).astype(np.int64)
        ok = (ui >= 0) & (vi >= 0) & (ui < W) & (vi < H) & (frente > 0.15)
        # z-buffer grosseiro (blocos de 3 px): o ponto mais perto da câmera em cada bloco
        b = 3
        zb = np.full(((H + b - 1) // b, (W + b - 1) // b), -np.inf)
        np.maximum.at(zb, (vi[ok] // b, ui[ok] // b), z[ok])
        tol = 2.5 * float(np.ptp(malha.v, axis=0).max()) / 100.0
        vis = ok.copy()
        vis[ok] = z[ok] >= zb[vi[ok] // b, ui[ok] // b] - tol
        if v.espelho:
            visto_espelho += vis
        else:
            visto_real += vis
        if not vis.any() or v.imagem is None:
            continue
        img = v.imagem if v.imagem.ndim == 3 else cv2.cvtColor(v.imagem, cv2.COLOR_GRAY2BGR)
        if img.shape[:2] != (H, W):
            img = cv2.resize(img, (W, H))
        c = img[vi[vis], ui[vis]][:, ::-1].astype(np.float64)
        w = frente[vis] ** 2
        acum[vis] += c * w[:, None]
        peso[vis] += w
    # EVIDÊNCIA de cada ponto (pedido do doug, 17/11): 0 = observado numa foto de verdade; 1 = inferido (só a vista
    # espelhada, isto é, simetria); 2 = desconhecido (nenhuma foto viu: forma vem só do recorte das silhuetas/inflar)
    malha.evidencia = np.where(visto_real > 0, 0, np.where(visto_espelho > 0, 1, 2)).astype(np.uint8)
    tem = peso > 0
    cobertura = float(tem.mean()) if len(tem) else 0.0
    cores = np.full((len(malha.v), 3), 200.0)
    if tem.any():
        cores[tem] = acum[tem] / peso[tem, None]
        if (~tem).any():
            arv = cKDTree(malha.v[tem])
            _, idx = arv.query(malha.v[~tem])
            cores[~tem] = cores[tem][idx]
    return cores.astype(np.uint8), round(100 * cobertura, 1)


def camadas_da_malha(malha, k_max=6):
    """Separa a superfície em camadas pela cor (casca, tela, olhos, borracha...) -> rótulo por triângulo."""
    if malha.cores is None or not len(malha.f):
        return None, {}
    lab = cv2.cvtColor(malha.cores.reshape(-1, 1, 3)[:, :, ::-1].copy(), cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5)
    amostra = lab if len(lab) <= 30000 else lab[np.random.default_rng(0).choice(len(lab), 30000, replace=False)]
    ant, cen = None, None
    for k in range(1, k_max + 1):
        comp, _, c = cv2.kmeans(amostra, k, None, crit, 2, cv2.KMEANS_PP_CENTERS)
        if ant is not None and comp > 0.7 * ant:
            break
        ant, cen = comp, c
    rv = np.argmin(np.stack([np.linalg.norm(lab - c, axis=1) for c in cen], 1), 1)
    rf = np.array([np.bincount(t, minlength=len(cen)).argmax() for t in rv[malha.f]]) if len(malha.f) < 400000 else rv[malha.f[:, 0]]
    nomes = {}
    for i, c in enumerate(cen):
        bgr = cv2.cvtColor(np.uint8([[np.clip(c, 0, 255)]]), cv2.COLOR_LAB2BGR)[0, 0]
        nomes[i] = "camada_%d_%02x%02x%02x" % (i, bgr[2], bgr[1], bgr[0])
    return rf.astype(np.int32), nomes


def de_fotos(fotos, altura_mm=100.0, res=112, simetria=True, **kw):
    """Atalho: fotos = lista de dicts {imagem, yaw, pitch, caixa?, ponto?, yaw_aproximado?}. Recorta cada uma (contorno)
    e reconstrói. Devolve (malha, relatório, recortes)."""
    from . import contorno as C
    vistas, recortes = [], []
    for k, f in enumerate(fotos):
        img, _ = C.ler_imagem(f["imagem"])
        seg = C.segmentar(img, caixa=f.get("caixa"), ponto=f.get("ponto"))
        recortes.append(dict(nome=f.get("nome", "foto_%d" % k), confianca=seg["confianca"], caixa=seg["caixa"]))
        foco = f.get("foco_px")
        if not foco and f.get("campo_de_visao"):                 # campo de visão horizontal em graus (celular ~ 65-75)
            foco = (img.shape[1] / 2.0) / math.tan(math.radians(float(f["campo_de_visao"])) / 2)
        vistas.append(Vista(seg["mascara"], img, f.get("yaw", 0), f.get("pitch", 0), f.get("yaw_aproximado", False), f.get("nome", "foto_%d" % k),
                            foco_px=foco))
    malha, rel = reconstruir(vistas, altura_mm, res, simetria, **kw)
    rel["recortes"] = recortes
    return malha, rel, recortes

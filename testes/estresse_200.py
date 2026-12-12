# -*- coding: utf-8 -*-
"""SCAN3D — ESTRESSE com GABARITO: 200 cenários sorteados (semente fixa), cada um com a resposta certa conhecida.
Escrito pelo Claude em 17/11/2026. Tudo FORA do Nerael (programa à parte), em um processo só.

 40 rastreio      robô andando/girando/mudando de tamanho em fundo sorteado, com ruído, borrão, luz e oclusão
 40 contorno      robô de gabarito em fundo liso, degradê, textura, ruído e JPEG (máscara verdadeira conhecida)
 30 geometria     caixa em perspectiva (foco), elipses (centro/eixos) e simetria inclinada
 50 reconstrução  5 robôs × 1, 2, 3 ou 5 fotos, inclinação e ângulo com erro de ±6°
 20 modelagem     receitas sorteadas: malha fechada, STL e DXF de ida e volta
 20 escanear      vídeo girando sorteado (volta inteira ou parcial, começo em ângulo qualquer)
Uso: python -X utf8 estresse_200.py [pasta_relatorio]
"""
import json
import math
import os
import sys
import tempfile
import time

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
import cv2  # noqa: E402

from scan3d import contorno as C, escanear as E, gabaritos as G, linhas as L, modelagem as M  # noqa: E402
from scan3d import rastreio as RA, reconstrucao as RC, render as R  # noqa: E402

rng = np.random.default_rng(20261117)
TMP = tempfile.mkdtemp(prefix="scan3d_estresse_")
NOMES = list(G.ROBOS)
res_casos = []


def registrar(grupo, nome, passou, medida, detalhe=""):
    res_casos.append(dict(grupo=grupo, caso=nome, passou=bool(passou), medida=medida, detalhe=detalhe))
    print("%s %-12s %-40s %s %s" % ("OK " if passou else "XX ", grupo, nome[:40], medida, detalhe), flush=True)


def fundo(tipo, h, w):
    if tipo == "liso":
        return np.full((h, w, 3), rng.integers(150, 250, 3), np.uint8)
    if tipo == "degrade":
        a, b = rng.integers(60, 250, 3), rng.integers(60, 250, 3)
        t = np.linspace(0, 1, h)[:, None, None]
        return np.broadcast_to(a * (1 - t) + b * t, (h, w, 3)).astype(np.uint8).copy()
    if tipo == "textura":
        f = rng.integers(0, 255, (h // 16 + 1, w // 16 + 1, 3), dtype=np.uint8)
        return cv2.GaussianBlur(cv2.resize(f, (w, h), interpolation=cv2.INTER_CUBIC), (0, 0), 2)
    f = np.full((h, w, 3), rng.integers(120, 220, 3), np.float32)
    return np.clip(f + rng.normal(0, 18, f.shape), 0, 255).astype(np.uint8)


def compor(obj, msk, fnd, x, y):
    out = fnd.copy()
    h, w = msk.shape
    H, W = out.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return out, np.zeros((H, W), np.uint8)
    sub = msk[y0 - y:y1 - y, x0 - x:x1 - x] > 0
    out[y0:y1, x0:x1][sub] = obj[y0 - y:y1 - y, x0 - x:x1 - x][sub]
    full = np.zeros((H, W), np.uint8)
    full[y0:y1, x0:x1] = sub
    return out, full


t_total = time.time()
# ===================================================================== 40 rastreio
for k in range(40):
    nome = NOMES[k % 5]
    pecas = G.robo(nome)
    yaw = float(rng.uniform(-40, 40))
    obj = R.imagem(pecas, yaw, 12, 160, contorno=False)
    msk = R.silhueta(pecas, yaw, 12, 160)
    tipo = ["liso", "degrade", "textura", "ruido"][k % 4]
    fnd = fundo(tipo, 360, 640)
    ruido = (k // 4) % 3
    oclusao = k % 5 == 0
    frs, gt = [], []
    for i in range(60):
        cx = 320 + 200 * math.sin(i / 14 + k)
        cy = 180 + 80 * math.sin(i / 9 + k)
        s = 0.8 + 0.25 * math.sin(i / 20)
        a = 12 * math.sin(i / 11)
        Mt = cv2.getRotationMatrix2D((80, 80), a, s)
        Mt[0, 2] += cx - 80
        Mt[1, 2] += cy - 80
        o = cv2.warpAffine(obj, Mt, (640, 360))
        m = cv2.warpAffine(msk, Mt, (640, 360), flags=cv2.INTER_NEAREST)
        f = fnd.copy()
        f[m > 0] = o[m > 0]
        if ruido == 1:
            f = np.clip(f + rng.normal(0, 10, f.shape), 0, 255).astype(np.uint8)
        elif ruido == 2:
            f = cv2.GaussianBlur(f, (5, 5), 0)
            f = cv2.convertScaleAbs(f, alpha=0.8 + 0.4 * math.sin(i / 7), beta=0)
        if oclusao and 25 <= i < 31:
            f[120:260, int(cx) - 40:int(cx) + 60] = (30, 30, 30)
        ys, xs = np.nonzero(m)
        frs.append(f)
        gt.append(((xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2, ys.max() - ys.min(), xs.min(), ys.min(), xs.max() - xs.min()))
    caixa0 = [gt[0][3], gt[0][4], gt[0][5], gt[0][2]]          # a caixa que a pessoa desenharia no 1º quadro
    try:
        tr = RA.rastrear(frs, caixa=caixa0)
        err = [math.hypot(r["centro"][0] - g[0], r["centro"][1] - g[1]) / g[2] for r, g in zip(tr, gt)]
        e_med, e_max = float(np.mean(err)), float(np.max(err))
        registrar("rastreio", "%s fundo=%s ruido=%d ocl=%s" % (nome, tipo, ruido, oclusao), e_med < 0.10 and e_max < 0.5,
                  "erro médio %.1f%% da altura, máx %.1f%%" % (100 * e_med, 100 * e_max))
    except Exception as ex:
        registrar("rastreio", nome, False, "QUEBROU %s" % ex)

# ===================================================================== 40 contorno
for k in range(40):
    nome = NOMES[k % 5]
    pecas = G.robo(nome)
    yaw, pitch = float(rng.uniform(-60, 60)), float(rng.uniform(0, 30))
    obj = R.imagem(pecas, yaw, pitch, 260, contorno=False)
    msk = R.silhueta(pecas, yaw, pitch, 260)
    tipo = ["liso", "degrade", "textura", "ruido"][k % 4]
    img, verdade = compor(obj, msk, fundo(tipo, 400, 400), int(rng.integers(20, 120)), int(rng.integers(20, 120)))
    jpeg = k % 3 == 0
    if jpeg:
        img = cv2.imdecode(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 55])[1], 1)
    ys, xs = np.nonzero(verdade)
    caixa = [xs.min() - 12, ys.min() - 12, xs.max() - xs.min() + 24, ys.max() - ys.min() + 24]
    sem = C.segmentar(img)
    com = C.segmentar(img, caixa=caixa)
    i1, i2 = C.iou(sem["mascara"], verdade), C.iou(com["mascara"], verdade)
    registrar("contorno", "%s fundo=%s jpeg=%s" % (nome, tipo, jpeg), i2 >= 0.85,
              "IoU sozinho %.2f, com caixa %.2f" % (i1, i2))

# ===================================================================== 30 geometria
for k in range(10):
    f = float(rng.uniform(500, 1100))
    w, h = 960, 720
    Rm = cv2.Rodrigues(rng.uniform(-0.6, 0.6, 3) + [0.3, 0.5, 0])[0]
    V = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float) * [1, rng.uniform(0.6, 1.4), rng.uniform(0.6, 1.4)]
    P = (Rm @ V.T).T + [0, 0, rng.uniform(6, 9)]
    uv = P[:, :2] / P[:, 2:] * f + [w / 2, h / 2]
    img = np.full((h, w, 3), 235, np.uint8)
    for a in range(8):
        for b in range(a + 1, 8):
            if np.sum(np.abs(np.sign(V[a]) - np.sign(V[b]))) == 2:
                cv2.line(img, tuple(uv[a].astype(int)), tuple(uv[b].astype(int)), (20, 20, 20), 3)
    vps, cam = L.pontos_de_fuga(img)
    e = abs(cam["foco_px"] - f) / f if cam else 1.0
    registrar("geometria", "caixa em perspectiva f=%.0f" % f, e < 0.15, "foco achado %s (erro %.0f%%)" % (cam and cam["foco_px"], 100 * e))
for k in range(10):
    img = np.full((400, 600, 3), 250, np.uint8)
    c = (float(rng.uniform(150, 450)), float(rng.uniform(120, 280)))
    ax = (float(rng.uniform(60, 180)), float(rng.uniform(30, 120)))
    ang = float(rng.uniform(0, 180))
    cv2.ellipse(img, (c, ax, ang), (0, 0, 0), 2)
    el = L.elipses(img)
    ok = bool(el) and min(math.hypot(e["centro"][0] - c[0], e["centro"][1] - c[1]) for e in el) < 4
    melhor = min(el, key=lambda e: math.hypot(e["centro"][0] - c[0], e["centro"][1] - c[1])) if el else None
    erro_eixo = abs(2 * melhor["eixos"][0] - max(ax)) / max(ax) if melhor else 1
    registrar("geometria", "elipse %.0fx%.0f" % ax, ok and erro_eixo < 0.08, "achou %d, erro do eixo %.1f%%" % (len(el), 100 * erro_eixo))
for k in range(10):
    nome = NOMES[k % 5]
    m = R.silhueta(G.robo(nome), 0, float(rng.uniform(0, 25)), 300)
    ang = float(rng.uniform(-15, 15))
    Rm = cv2.getRotationMatrix2D((150, 150), ang, 1.0)
    m2 = cv2.warpAffine(m, Rm, (300, 300), flags=cv2.INTER_NEAREST)
    s = L.eixo_de_simetria(m2)
    ys, xs = np.nonzero(m)
    xc = (xs.min() + xs.max()) / 2
    p = Rm @ np.array([xc, 150, 1.0])
    registrar("geometria", "simetria %s girado %.0f°" % (nome, ang), s["nota"] > 0.9 and abs(abs(s["inclinacao"]) - abs(ang)) < 3,
              "inclinação achada %.1f (real %.1f), nota %.3f" % (s["inclinacao"], ang, s["nota"]))

# ===================================================================== 50 reconstrução
CONJ = [[(0, 12)], [(0, 12), (90, 12)], [(0, 12), (40, 15), (90, 10)], [(0, 10), (45, 20), (90, 10), (135, 15), (180, 10)]]
for k in range(50):
    nome = NOMES[k % 5]
    pecas = G.robo(nome)
    conj = CONJ[(k // 5) % 4]
    jitter = k % 2 == 1
    tam = G.tamanho(pecas)
    vs = []
    for y, p in conj:
        p2 = p + float(rng.uniform(-5, 10))
        vs.append(RC.Vista(R.silhueta(pecas, y, p2, 320), R.imagem(pecas, y, p2, 320, contorno=False),
                           y + (float(rng.uniform(-6, 6)) if jitter else 0), p2, yaw_aproximado=jitter, nome="y%d" % y))
    try:
        m, rel = RC.reconstruir(vs, altura_mm=float(tam[1]), res=96)
        novas = [R.fidelidade(m, R.silhueta(pecas, y, p, 320), y, p, buscar_angulo=0)[0]["nota_pct"] for y, p in [(60, 25), (135, 10), (-20, 40)]]
        tr = np.ptp(m.v, axis=0)
        ed = [abs(tr[i] - tam[i]) / tam[i] for i in (0, 2)]
        limite = 55 if len(conj) == 1 else 68
        registrar("reconstrucao", "%s %d foto(s) erro_ang=%s" % (nome, len(conj), jitter), np.mean(novas) >= limite and m.fechada(),
                  "ângulos novos %.1f%%; largura %.0f%% prof. %.0f%%; evid. obs %.0f%%" % (np.mean(novas), 100 * ed[0], 100 * ed[1],
                                                                                         rel["evidencia"].get("observado_pct") or 0))
    except Exception as ex:
        registrar("reconstrucao", nome, False, "QUEBROU %s: %s" % (type(ex).__name__, ex))

# ===================================================================== 20 modelagem
FORMAS = ["esfera", "caixa", "cilindro", "capsula", "toro", "cone"]
for k in range(20):
    passos = []
    for i in range(int(rng.integers(2, 7))):
        f = FORMAS[int(rng.integers(0, 6))]
        c = rng.uniform(-30, 30, 3).round(1).tolist()
        rot = rng.uniform(-90, 90, 3).round(0).tolist() if rng.random() < 0.4 else None
        p = {"forma": f, "centro": c, "rot": rot, "op": "cortar" if (i > 0 and rng.random() < 0.25) else "juntar"}
        if f == "esfera":
            p["raio"] = float(rng.uniform(5, 25))
        elif f == "caixa":
            p.update(tamanho=rng.uniform(8, 40, 3).round(1).tolist(), raio_canto=float(rng.uniform(0, 3)))
        elif f == "cilindro":
            p.update(raio=float(rng.uniform(4, 15)), altura=float(rng.uniform(8, 40)))
        elif f == "capsula":
            p.update(a=rng.uniform(-30, 30, 3).tolist(), b=rng.uniform(-30, 30, 3).tolist(), raio=float(rng.uniform(3, 10)))
        elif f == "toro":
            p.update(raio_maior=float(rng.uniform(10, 25)), raio_menor=float(rng.uniform(2, 6)))
        else:
            p.update(raio_base=float(rng.uniform(5, 15)), raio_topo=float(rng.uniform(0, 8)), altura=float(rng.uniform(10, 30)))
        passos.append(p)
    if k % 3 == 0:
        passos.append({"oco": float(rng.uniform(1, 3))})
    try:
        m, g = M.construir({"nome": "aleatorio_%d" % k, "passos": passos}, res=96)
        if not len(m.f):
            registrar("modelagem", "receita %d" % k, True, "resultado vazio (cortes comeram tudo) e sem erro")
            continue
        out = M.exportar_tudo(m, TMP, "rec%d" % k)
        m2 = M.ler_stl(out["stl"])
        ida_volta = abs(m2.volume() - m.volume()) / max(1e-6, abs(m.volume())) < 1e-3
        registrar("modelagem", "receita %d (%d passos)" % (k, len(passos)), m.fechada() and m.volume() > 0 and ida_volta,
                  "fechada=%s volume=%.0f mm³ STL ida e volta=%s" % (m.fechada(), m.volume(), ida_volta))
    except Exception as ex:
        registrar("modelagem", "receita %d" % k, False, "QUEBROU %s: %s" % (type(ex).__name__, ex))

# ===================================================================== 20 escanear
for k in range(20):
    nome = NOMES[k % 5]
    pecas = G.robo(nome)
    tam = G.tamanho(pecas)
    inteira = k % 2 == 0
    ini = float(rng.uniform(-60, 60))
    passo = float(rng.uniform(9, 14))
    n = int((420 if inteira else 100) / passo)
    ang = [ini + i * passo for i in range(n)]
    pitch = float(rng.uniform(5, 20))
    frs = [R.imagem(pecas, a, pitch, 320, contorno=False) for a in ang]
    try:
        m, rel = E.escanear(frs, os.path.join(TMP, "esc%d" % k), altura_mm=float(tam[1]), caixa=[20, 20, 280, 280], n_chaves=10,
                            res=80, pitch=pitch, volta_graus=None if inteira else passo * (n - 1))
        tr = np.ptp(m.v, axis=0)
        ed = [abs(tr[i] - tam[i]) / tam[i] for i in (0, 2)]
        limite = 0.15 if inteira else 0.35
        registrar("escanear", "%s %s início %.0f°" % (nome, "volta inteira" if inteira else "100° só", ini),
                  max(ed) < limite and (rel["fidelidade_media_pct"] or 0) > 65,
                  "fidelidade %.1f%%; largura %.0f%% prof. %.0f%%; %s" % (rel["fidelidade_media_pct"] or 0, 100 * ed[0], 100 * ed[1], rel["angulos"][:60]))
    except Exception as ex:
        registrar("escanear", nome, False, "QUEBROU %s: %s" % (type(ex).__name__, ex))

# ===================================================================== relatório
grupos = {}
for r in res_casos:
    g = grupos.setdefault(r["grupo"], [0, 0])
    g[0] += r["passou"]
    g[1] += 1
tot = sum(g[0] for g in grupos.values())
print("\nRESULTADO: %d de %d passaram em %.0f s" % (tot, len(res_casos), time.time() - t_total))
for k, (a, b) in grupos.items():
    print("  %-12s %d/%d" % (k, a, b))
pasta = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, "resultados")
os.makedirs(pasta, exist_ok=True)
with open(os.path.join(pasta, "estresse_200.json"), "w", encoding="utf-8") as fh:
    json.dump(dict(quando=time.strftime("%Y-%m-%d %H:%M:%S"), passou=tot, total=len(res_casos), por_grupo=grupos,
                   segundos=round(time.time() - t_total), casos=res_casos), fh, ensure_ascii=False, indent=1)

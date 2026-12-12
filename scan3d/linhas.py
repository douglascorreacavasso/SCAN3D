# -*- coding: utf-8 -*-
"""SCAN3D — RASTREIO GEOMÉTRICO: linhas retas, pontos de fuga (os 3 eixos do objeto), círculos/elipses (rodas, olhos,
o arco do fone do EMO), eixo de espelho (simetria esquerda/direita) e as linhas 3D das quinas de uma malha.

Escrito pelo Claude em 17/11/2026 (infraestrutura). OpenCV puro: detector de segmentos LSD + RANSAC + fitEllipse.
"""
import math

import cv2
import numpy as np


# ===================================================================== segmentos de reta
def segmentos(img, min_frac=0.025, max_seg=1500):
    """Segmentos retos (LSD). min_frac = tamanho mínimo em fração da diagonal. Devolve array N x 4 (x1, y1, x2, y2)."""
    g = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = g.shape
    e = min(1.0, 1000.0 / max(h, w))
    if e < 1:
        g = cv2.resize(g, (int(w * e), int(h * e)), interpolation=cv2.INTER_AREA)
    lsd = cv2.createLineSegmentDetector()
    seg = lsd.detect(g)[0]
    if seg is None:
        return np.zeros((0, 4), np.float32)
    seg = seg.reshape(-1, 4) / e
    comp = np.hypot(seg[:, 2] - seg[:, 0], seg[:, 3] - seg[:, 1])
    seg = seg[comp >= min_frac * math.hypot(h, w)]
    comp = np.hypot(seg[:, 2] - seg[:, 0], seg[:, 3] - seg[:, 1])
    return seg[np.argsort(-comp)][:max_seg].astype(np.float32)


def _linha_h(s):
    """Reta em coordenadas homogêneas pelos dois pontos do segmento."""
    p = np.stack([s[:, 0], s[:, 1], np.ones(len(s))], 1)
    q = np.stack([s[:, 2], s[:, 3], np.ones(len(s))], 1)
    L = np.cross(p, q)
    return L / np.maximum(np.linalg.norm(L[:, :2], axis=1, keepdims=True), 1e-12)


def _concorda(seg, v, tol_graus):
    """O segmento aponta para o ponto de fuga v (homogêneo)? Ângulo entre o segmento e a reta meio->v."""
    m = np.stack([(seg[:, 0] + seg[:, 2]) / 2, (seg[:, 1] + seg[:, 3]) / 2], 1)
    d = np.stack([seg[:, 2] - seg[:, 0], seg[:, 3] - seg[:, 1]], 1)
    if abs(v[2]) < 1e-9:
        alvo = np.tile(v[:2], (len(seg), 1))
    else:
        alvo = v[:2] / v[2] - m
    cos = np.abs((d * alvo).sum(1)) / (np.linalg.norm(d, axis=1) * np.linalg.norm(alvo, axis=1) + 1e-12)
    return cos >= math.cos(math.radians(tol_graus))


def pontos_de_fuga(img, seg=None, n_max=3, tentativas=600, tol_graus=2.0, semente=0):
    """Até 3 pontos de fuga por RANSAC. Devolve lista de dicts e a câmera estimada (foco, rotação) quando dá."""
    if seg is None:
        seg = segmentos(img)
    h, w = img.shape[:2]
    rng = np.random.default_rng(semente)
    resto = np.ones(len(seg), bool)
    comp = np.hypot(seg[:, 2] - seg[:, 0], seg[:, 3] - seg[:, 1])
    out = []
    for _ in range(n_max):
        idx = np.nonzero(resto)[0]
        if len(idx) < 4:
            break
        L = _linha_h(seg[idx])
        melhor, mel_v = None, None
        for _ in range(int(tentativas)):
            a, b = rng.choice(len(idx), 2, replace=False)
            v = np.cross(L[a], L[b])
            if not np.all(np.isfinite(v)) or np.linalg.norm(v) < 1e-12:
                continue
            v = v / np.linalg.norm(v)
            ok = _concorda(seg[idx], v, tol_graus)
            nota = comp[idx][ok].sum()
            if melhor is None or nota > melhor:
                melhor, mel_v, mel_ok = nota, v, ok
        if mel_v is None or mel_ok.sum() < 4:
            break
        # refino: menor autovetor das retas que concordam (mínimos quadrados)
        Li = L[mel_ok] * comp[idx][mel_ok][:, None]
        _, _, Vt = np.linalg.svd(Li)
        v = Vt[-1]
        v = v / np.linalg.norm(v)
        ok = _concorda(seg[idx], v, tol_graus)
        resto[idx[ok]] = False
        if abs(v[2]) > 1e-9 and np.hypot(*(v[:2] / v[2])) < 50 * max(h, w):
            pt = (v[:2] / v[2]).tolist()
            dirc = np.array(pt) - np.array([w / 2, h / 2])
            infinito = False
        else:
            pt = None
            dirc = v[:2]
            infinito = True
        ang = math.degrees(math.atan2(dirc[1], dirc[0])) % 180
        out.append(dict(ponto=None if pt is None else [round(pt[0], 1), round(pt[1], 1)], no_infinito=infinito,
                        direcao_graus=round(ang, 1), segmentos=int(ok.sum()), soma_comprimento=round(float(comp[idx][ok].sum()), 1),
                        eixo="vertical" if 60 < ang < 120 else "horizontal/profundidade", indices=idx[ok].tolist()))
    camera = _camera_dos_pontos(out, w, h)
    return out, camera


def _camera_dos_pontos(vps, w, h):
    """Com 2 pontos de fuga finitos e ortogonais: foco f² = -(v1-p)·(v2-p) (p = meio da imagem) e a rotação."""
    fin = [v for v in vps if v["ponto"] is not None]
    p = np.array([w / 2.0, h / 2.0])
    for i in range(len(fin)):
        for j in range(i + 1, len(fin)):
            a, b = np.array(fin[i]["ponto"]) - p, np.array(fin[j]["ponto"]) - p
            f2 = -float(a @ b)
            if f2 > (0.3 * max(w, h)) ** 2 and f2 < (8 * max(w, h)) ** 2:
                f = math.sqrt(f2)
                r1 = np.array([a[0], a[1], f]); r1 /= np.linalg.norm(r1)
                r2 = np.array([b[0], b[1], f]); r2 /= np.linalg.norm(r2)
                r3 = np.cross(r1, r2)
                R = np.stack([r1, r2, r3], 1)
                return dict(foco_px=round(f, 1), campo_de_visao_graus=round(math.degrees(2 * math.atan(w / (2 * f))), 1),
                            rotacao=np.round(R, 4).tolist(), pares=[i, j])
    return None


# ===================================================================== elipses (círculos vistos de lado)
def elipses(img, mascara=None, min_eixo=8, max_n=40, erro_max=0.06):
    """Elipses fechadas nas bordas: rodas, olhos, botões, o arco do fone. inclinacao = quanto o círculo está virado
    em relação à câmera (0 = de frente; acos(menor/maior))."""
    g = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    ed = cv2.Canny(cv2.GaussianBlur(g, (5, 5), 0), 40, 120)
    if mascara is not None:
        ed[cv2.dilate((np.asarray(mascara) > 0).astype(np.uint8), np.ones((7, 7), np.uint8)) == 0] = 0
    cs, _ = cv2.findContours(ed, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    out = []
    for c in cs:
        if len(c) < 30:
            continue
        (cx, cy), (a, b), ang = cv2.fitEllipse(c)
        maior, menor = max(a, b) / 2, min(a, b) / 2
        if menor < min_eixo / 2 or maior > 3 * max(g.shape) or not np.isfinite([cx, cy, a, b]).all():
            continue
        # erro: distância normalizada dos pontos do contorno à elipse
        t = math.radians(ang)
        p = c[:, 0, :].astype(np.float64) - [cx, cy]
        x = p[:, 0] * math.cos(t) + p[:, 1] * math.sin(t)
        y = -p[:, 0] * math.sin(t) + p[:, 1] * math.cos(t)
        r = np.sqrt((x / (a / 2)) ** 2 + (y / (b / 2)) ** 2)
        erro = float(np.median(np.abs(r - 1)))
        cobertura = len(c) / (math.pi * (1.5 * (a + b) / 2 - math.sqrt(a * b / 4)) * 2 + 1e-6)
        if erro > erro_max or cobertura < 0.45:
            continue
        out.append(dict(centro=[round(cx, 1), round(cy, 1)], eixos=[round(maior, 1), round(menor, 1)], angulo=round(ang, 1),
                        inclinacao_graus=round(math.degrees(math.acos(min(1, menor / maior))), 1), erro=round(erro, 4),
                        cobertura=round(min(1.0, cobertura), 2)))
    # tira repetidas (borda de dentro e de fora da mesma roda)
    out.sort(key=lambda e: e["erro"])
    final = []
    for e in out:
        if all(math.hypot(e["centro"][0] - f["centro"][0], e["centro"][1] - f["centro"][1]) > 0.3 * f["eixos"][1]
               or abs(e["eixos"][0] - f["eixos"][0]) > 0.25 * f["eixos"][0] for f in final):
            final.append(e)
        if len(final) >= max_n:
            break
    return final


# ===================================================================== eixo de espelho
def eixo_de_simetria(mascara, max_inclinacao=20, passo=1.0):
    """Reta vertical (pode inclinar até ±max_inclinacao°) que melhor espelha a silhueta. Devolve x do eixo (px),
    inclinação (graus; o eixo aponta para `direcao` = (-sen, cos) na imagem com y para baixo) e nota (IoU da silhueta com o espelho dela: 1 = simetria perfeita)."""
    m = (np.asarray(mascara) > 0).astype(np.uint8)
    if m.sum() < 20:
        return dict(x=None, inclinacao=0.0, nota=0.0)
    H, W = m.shape
    e = min(1.0, 220.0 / max(H, W))
    s = cv2.resize(m, (max(8, int(W * e)), max(8, int(H * e))), interpolation=cv2.INTER_AREA) if e < 1 else m
    ys, xs = np.nonzero(s)
    cx, cy = xs.mean(), ys.mean()
    melhor = (-1, 0, 0)
    for ang in np.arange(-max_inclinacao, max_inclinacao + 1e-9, passo):
        R = cv2.getRotationMatrix2D((cx, cy), ang, 1.0)
        r = cv2.warpAffine(s, R, (s.shape[1], s.shape[0]), flags=cv2.INTER_NEAREST)
        col = r.sum(0).astype(np.float64)
        if col.sum() == 0:
            continue
        xs_ = np.nonzero(col)[0]
        for xc2 in np.arange(xs_.min() + 0.25 * (xs_.max() - xs_.min()), xs_.max() - 0.25 * (xs_.max() - xs_.min()) + 1e-9, 0.5):
            # espelho em torno da coluna xc2: x' = 2*xc2 - x
            M = np.float32([[-1, 0, 2 * xc2], [0, 1, 0]])
            f = cv2.warpAffine(r, M, (r.shape[1], r.shape[0]), flags=cv2.INTER_NEAREST)
            inter = (r & f).sum()
            uni = (r | f).sum()
            nota = inter / uni if uni else 0
            if nota > melhor[0]:
                melhor = (nota, ang, xc2)
    nota, ang, xc2 = melhor
    # leva o x do eixo (na imagem girada, na altura do centro) de volta para a imagem real
    return dict(x=round(float(cx + (xc2 - cx) * math.cos(math.radians(ang))) / e, 1),
                y_centro=round(float(cy) / e, 1), inclinacao=round(float(ang), 1), nota=round(float(nota), 4),
                direcao=[round(-math.sin(math.radians(ang)), 4), round(math.cos(math.radians(ang)), 4)])


# ===================================================================== linhas 3D da malha (quinas) -> CAD
def quinas(malha, angulo_min=35.0):
    """Arestas vivas da malha (ângulo entre os dois triângulos >= angulo_min) como segmentos 3D."""
    f = malha.f
    if len(f) == 0:
        return np.zeros((0, 2, 3), np.float32)
    n, ln = malha.normais_faces()
    n = n / np.maximum(ln[:, None], 1e-12)
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    dono = np.tile(np.arange(len(f)), 3)
    es = np.sort(e, axis=1)
    chave = es[:, 0].astype(np.int64) * (len(malha.v) + 1) + es[:, 1]
    ordem = np.argsort(chave)
    ch, do = chave[ordem], dono[ordem]
    igual = ch[1:] == ch[:-1]
    a, b = do[:-1][igual], do[1:][igual]
    cos = (n[a] * n[b]).sum(1)
    viva = cos < math.cos(math.radians(angulo_min))
    pares = es[ordem][:-1][igual][viva]
    return malha.v[pares]


def salvar_dxf_linhas(caminho, segs3d, camada="QUINAS"):
    L = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"]
    for a, b in segs3d:
        L += ["0", "LINE", "8", camada, "10", "%.4f" % a[0], "20", "%.4f" % a[1], "30", "%.4f" % a[2],
              "11", "%.4f" % b[0], "21", "%.4f" % b[1], "31", "%.4f" % b[2]]
    L += ["0", "ENDSEC", "0", "EOF"]
    with open(caminho, "w", encoding="ascii", newline="\r\n") as fh:
        fh.write("\n".join(L) + "\n")
    return caminho


def desenhar(img, seg=None, vps=None, els=None, eixo=None, caminho=None):
    out = img.copy()
    cores = [(60, 80, 230), (60, 200, 90), (230, 140, 50)]
    usado = set()
    if vps:
        for k, v in enumerate(vps):
            for i in v["indices"]:
                s = seg[i]
                cv2.line(out, (int(s[0]), int(s[1])), (int(s[2]), int(s[3])), cores[k % 3], 2)
                usado.add(i)
    if seg is not None:
        for i, s in enumerate(seg):
            if i not in usado:
                cv2.line(out, (int(s[0]), int(s[1])), (int(s[2]), int(s[3])), (170, 170, 170), 1)
    for e in els or []:
        cv2.ellipse(out, (tuple(map(int, e["centro"])), (int(2 * e["eixos"][0]), int(2 * e["eixos"][1])), e["angulo"]), (40, 210, 240), 2)
    if eixo and eixo.get("x") is not None:
        t = math.radians(eixo["inclinacao"])
        x, y = eixo["x"], eixo.get("y_centro", img.shape[0] / 2)
        L = img.shape[0]
        cv2.line(out, (int(x + L * math.sin(t)), int(y - L * math.cos(t))), (int(x - L * math.sin(t)), int(y + L * math.cos(t))), (200, 60, 200), 2)
    if caminho:
        cv2.imencode(".png", out)[1].tofile(caminho)
    return out

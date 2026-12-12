# -*- coding: utf-8 -*-
"""SCAN3D — desenhar a malha de um ângulo (silhueta e imagem com sombra) e medir a FIDELIDADE contra a foto.

Escrito pelo Claude em 17/11/2026 (infraestrutura). Sem placa de vídeo: projeção em numpy + preenchimento do OpenCV.
Câmera: gira o objeto em volta do eixo Y (yaw: 0 = de frente; 90 = câmera do lado +X, isto é, à direita de quem olha
o robô de frente) e
inclina (pitch: positivo = câmera mais alta olhando para baixo). Projeção ortográfica ou com perspectiva (foco_rel).
"""
import math

import cv2
import numpy as np


def matriz_vista(yaw=0.0, pitch=0.0, roll=0.0):
    """Leva coordenadas do objeto (X dir, Y cima, Z frente) para a câmera (x dir, y cima, z para a câmera)."""
    a, b, c = math.radians(yaw), math.radians(pitch), math.radians(roll)
    Ry = np.array([[math.cos(a), 0, -math.sin(a)], [0, 1, 0], [math.sin(a), 0, math.cos(a)]])
    Rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    Rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Rz @ Rx @ Ry


def projetar(v, yaw=0.0, pitch=0.0, roll=0.0, foco_rel=None):
    """Vértices -> (u, v, profundidade) em unidades do objeto, y da imagem para baixo. foco_rel = distância da câmera
    em múltiplos do tamanho do objeto (None = ortográfica)."""
    R = matriz_vista(yaw, pitch, roll)
    c = v.mean(0) if len(v) else np.zeros(3)
    p = (v - c) @ R.T
    if foco_rel:
        tam = float(np.ptp(v, axis=0).max()) or 1.0
        d = foco_rel * tam
        s = d / np.maximum(d - p[:, 2], 1e-3)
        return np.stack([p[:, 0] * s, -p[:, 1] * s, p[:, 2]], 1)
    return np.stack([p[:, 0], -p[:, 1], p[:, 2]], 1)


def _encaixar(uv, lado, margem=0.08, caixa=None):
    """Escala uv para caber num quadro lado x lado (ou numa caixa x, y, w, h)."""
    mn, mx = uv[:, :2].min(0), uv[:, :2].max(0)
    tam = np.maximum(mx - mn, 1e-9)
    if caixa is None:
        W = H = lado
        s = (1 - 2 * margem) * lado / tam.max()
        off = np.array([W, H]) / 2 - s * (mn + mx) / 2
        return uv[:, :2] * s + off, (W, H), s, off
    x, y, w, h = caixa
    s = h / tam[1]
    off = np.array([x + w / 2, y + h / 2]) - s * (mn + mx) / 2
    return uv[:, :2] * s + off, None, s, off


def silhueta(malha_ou_lista, yaw=0.0, pitch=0.0, lado=512, tamanho=None, caixa=None, foco_rel=None, roll=0.0):
    """Máscara (uint8) da silhueta. tamanho=(W, H) da imagem de saída quando se usa caixa (para comparar com a foto)."""
    malhas = malha_ou_lista if isinstance(malha_ou_lista, (list, tuple)) else [malha_ou_lista]
    V = np.concatenate([m.v for m in malhas if len(m.f)])
    uvz = projetar(V, yaw, pitch, roll, foco_rel)
    pts, wh, s, off = _encaixar(uvz, lado, caixa=caixa)
    W, H = (tamanho if tamanho else wh)
    out = np.zeros((int(H), int(W)), np.uint8)
    base = 0
    for m in malhas:
        if not len(m.f):
            continue
        tri = np.round(pts[base:base + len(m.v)][m.f] * 4).astype(np.int32)   # 2 bits de subpixel
        cv2.fillPoly(out, list(tri), 1, lineType=cv2.LINE_8, shift=2)
        base += len(m.v)
    return out


def imagem(malha_ou_lista, yaw=0.0, pitch=0.0, lado=640, cores=None, fundo=(245, 243, 238), foco_rel=None, contorno=True):
    """Imagem com sombra (luz de cima-frente), pintando de trás para frente. cores = lista de RGB por malha
    (ou usa a cor por vértice da malha)."""
    malhas = malha_ou_lista if isinstance(malha_ou_lista, (list, tuple)) else [malha_ou_lista]
    V = np.concatenate([m.v for m in malhas if len(m.f)])
    uvz = projetar(V, yaw, pitch, 0.0, foco_rel)
    pts, _, _, _ = _encaixar(uvz, lado)
    out = np.full((lado, lado, 3), fundo[::-1], np.uint8)
    R = matriz_vista(yaw, pitch)
    luz = np.array([0.35, 0.75, 0.55])
    luz = luz / np.linalg.norm(luz)
    tris, prof, cor = [], [], []
    base = 0
    for k, m in enumerate(malhas):
        if not len(m.f):
            continue
        n, ln = m.normais_faces()
        n = (n / np.maximum(ln[:, None], 1e-12)) @ R.T
        frente = n[:, 2] > -0.05
        f = m.f[frente]
        nn = n[frente]
        if cores is not None and k < len(cores) and cores[k] is not None:
            c = np.tile(np.asarray(cores[k], np.float32), (len(f), 1))
        elif m.cores is not None:
            c = m.cores[f].mean(1).astype(np.float32)
        else:
            c = np.tile(np.float32([200, 200, 205]), (len(f), 1))
        luzv = 0.35 + 0.65 * np.clip(nn @ luz, 0, 1)
        c = np.clip(c * luzv[:, None], 0, 255)
        tris.append(pts[base:base + len(m.v)][f])
        prof.append(uvz[base:base + len(m.v)][f][:, :, 2].mean(1))
        cor.append(c)
        base += len(m.v)
    if not tris:
        return out
    T = np.concatenate(tris)
    Z = np.concatenate(prof)
    C = np.concatenate(cor)
    ordem = np.argsort(Z)                      # de trás para frente
    Ti = np.round(T[ordem] * 4).astype(np.int32)
    Ci = C[ordem][:, ::-1].astype(np.uint8)
    for t, c in zip(Ti, Ci):
        cv2.fillConvexPoly(out, t, (int(c[0]), int(c[1]), int(c[2])), lineType=cv2.LINE_AA, shift=2)
    if contorno:
        s = silhueta(malhas, yaw, pitch, lado, foco_rel=foco_rel)
        cs, _ = cv2.findContours(s, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(out, cs, -1, (70, 70, 80), 1, cv2.LINE_AA)
    return out


# ===================================================================== fidelidade réplica x foto
def _dist_contornos(a, b):
    """Distância média entre os contornos de duas máscaras (px), nos dois sentidos."""
    def borda(m):
        return cv2.morphologyEx(m, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
    ba, bb = borda(a), borda(b)
    if not ba.any() or not bb.any():
        return float("inf")
    da = cv2.distanceTransform((~ba).astype(np.uint8), cv2.DIST_L2, 3)
    db = cv2.distanceTransform((~bb).astype(np.uint8), cv2.DIST_L2, 3)
    return float((db[ba].mean() + da[bb].mean()) / 2)


def fidelidade(malha_ou_lista, referencia_mascara, yaw=0.0, pitch=0.0, buscar_angulo=10.0, foco_rel=None):
    """Compara a silhueta da réplica com a silhueta da foto. Encaixa por altura e centro e depois refina escala,
    posição e (se buscar_angulo > 0) yaw/pitch em ±buscar_angulo°. Devolve nota em % (IoU), distância média dos
    contornos em % da altura, os ângulos achados e a imagem de sobreposição (verde = foto, vermelho = réplica)."""
    ref = (np.asarray(referencia_mascara) > 0).astype(np.uint8)
    H, W = ref.shape
    ys, xs = np.nonzero(ref)
    if len(xs) < 20:
        raise ValueError("a referência não tem objeto (máscara vazia)")
    caixa = [xs.min(), ys.min(), xs.max() - xs.min() + 1, ys.max() - ys.min() + 1]
    alt = caixa[3]

    cache = {}

    def nota(yw, pt, esc=1.0, dx=0.0, dy=0.0):
        k = (round(yw, 3), round(pt, 3))
        if k not in cache:                      # desenha 1 vez por ângulo; escala e posição só deslocam a máscara
            cache[k] = silhueta(malha_ou_lista, yw, pt, tamanho=(W, H), caixa=caixa, foco_rel=foco_rel)
        s = cache[k]
        if esc != 1.0 or dx or dy:
            cx, cy = caixa[0] + caixa[2] / 2, caixa[1] + caixa[3] / 2
            M = np.float32([[esc, 0, cx - esc * cx + dx], [0, esc, cy - esc * cy + dy]])
            s = cv2.warpAffine(s, M, (W, H), flags=cv2.INTER_NEAREST)
        u = (s | ref).sum()
        return ((s & ref).sum() / u if u else 0.0), s

    melhor = (nota(yaw, pitch)[0], yaw, pitch, 1.0, 0.0, 0.0)
    if buscar_angulo > 0:
        for passo in (buscar_angulo / 2, buscar_angulo / 5):
            for dyaw in (-2, -1, 0, 1, 2):
                for dpit in (-1, 0, 1):
                    yw, pt = melhor[1] + dyaw * passo, melhor[2] + dpit * passo
                    if abs(yw - yaw) > buscar_angulo + 1e-6 or abs(pt - pitch) > buscar_angulo + 1e-6:
                        continue
                    v = nota(yw, pt)[0]
                    if v > melhor[0]:
                        melhor = (v, yw, pt, 1.0, 0.0, 0.0)
    for _ in range(2):
        for esc in (0.96, 1.0, 1.04):
            for dx in (-0.03 * alt, 0, 0.03 * alt):
                for dy in (-0.02 * alt, 0, 0.02 * alt):
                    v = nota(melhor[1], melhor[2], melhor[3] * esc, melhor[4] + dx, melhor[5] + dy)[0]
                    if v > melhor[0] + 1e-6:
                        melhor = (v, melhor[1], melhor[2], melhor[3] * esc, melhor[4] + dx, melhor[5] + dy)
    iou, s = nota(*melhor[1:])
    dist = _dist_contornos(s, ref)
    sob = np.full((H, W, 3), 250, np.uint8)
    sob[(ref > 0) & (s == 0)] = (120, 200, 120)        # só na foto (faltou na réplica)
    sob[(ref == 0) & (s > 0)] = (110, 110, 230)        # só na réplica (sobrou)
    sob[(ref > 0) & (s > 0)] = (205, 205, 205)
    return dict(nota_pct=round(100 * iou, 1), distancia_contorno_pct=round(100 * dist / alt, 2),
                yaw=round(melhor[1], 1), pitch=round(melhor[2], 1), escala=round(melhor[3], 3),
                faltou_pct=round(100 * ((ref > 0) & (s == 0)).sum() / max(1, ref.sum()), 1),
                sobrou_pct=round(100 * ((ref == 0) & (s > 0)).sum() / max(1, ref.sum()), 1)), sob

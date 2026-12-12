# -*- coding: utf-8 -*-
"""SCAN3D — RETIFICAR PLANOS. Claude, 06/12/2026 (infraestrutura).

A escultura por silhuetas sai com a superfície em degraus/ondas: uma face que no objeto é RETA (a frente do BMO, os
lados de uma caixa) vira um tapete ondulado. Aqui:
1) junta os triângulos vizinhos com a mesma direção (normal) em regiões;
2) cada região grande que cabe num plano (desvio pequeno) vira um plano de verdade;
3) cada ponto da malha vai para o plano da sua região; ponto que está em duas ou três regiões (aresta, quina) vai para o
   encontro dos planos (mínimos quadrados), então a aresta fica viva em vez de arredondada.
Superfície curva (cabeça redonda, perna cilíndrica) não forma plano e fica como estava.
"""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components


def _normais_faces(v, f):
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    a = np.linalg.norm(n, axis=1)
    return n / np.maximum(a, 1e-12)[:, None], 0.5 * a


def _vizinhas(f):
    """Pares de faces que dividem uma aresta."""
    m = len(f)
    ar = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    dono = np.tile(np.arange(m), 3)
    ar = np.sort(ar, axis=1)
    chave = ar[:, 0].astype(np.int64) * (int(f.max()) + 1) + ar[:, 1]
    ordem = np.argsort(chave, kind="stable")
    ch, dn = chave[ordem], dono[ordem]
    mesmo = ch[1:] == ch[:-1]
    return dn[:-1][mesmo], dn[1:][mesmo]


def regioes_planas(v, f, angulo_graus=12.0, desvio_mm=None, area_min_frac=0.004):
    """Devolve (rotulo por face: -1 = não é plano, lista de planos (normal, d, area))."""
    n, area = _normais_faces(v, f)
    area = np.maximum(area, 1e-9)                       # triângulo achatado (área 0) não pode zerar o peso
    a, b = _vizinhas(f)
    m = len(f)
    cos_lim = np.cos(np.radians(angulo_graus))
    tam = float(np.ptp(v, axis=0).max())
    desvio = desvio_mm if desvio_mm is not None else 0.006 * tam
    # normal ALISADA (média com as vizinhas, 2 voltas): o degrau de voxel da escultura não quebra a região
    G = coo_matrix((np.ones(len(a)), (a, b)), shape=(m, m)).tocsr()
    G = G + G.T
    ns = n * area[:, None]
    for _ in range(2):
        ns = ns + G @ ns
    ns = ns / np.maximum(np.linalg.norm(ns, axis=1, keepdims=True), 1e-12)
    cen_f = v[f].mean(1)
    viz_ptr, viz_idx = G.indptr, G.indices
    area_tot = float(area.sum())
    rotulo = np.full(m, -1, np.int64)
    tentado = np.zeros(m, bool)
    planos = []
    # sementes: as faces mais "planas" (normal alisada concorda com a própria) primeiro
    ordem = np.argsort(-(ns * n).sum(1) * area)
    for s0 in ordem:
        if rotulo[s0] >= 0 or tentado[s0]:
            continue
        # crescer a partir da semente comparando com a direção DA REGIÃO (não da vizinha: assim não escorrega por curva)
        nr, p0 = ns[s0].copy(), cen_f[s0].copy()
        reg, fila, dentro = [s0], [s0], {s0}
        prox_ajuste = 16
        while fila:
            i = fila.pop()
            for j in viz_idx[viz_ptr[i]:viz_ptr[i + 1]]:
                if j in dentro or rotulo[j] >= 0:
                    continue
                if ns[j] @ nr > cos_lim and abs((cen_f[j] - p0) @ nr) < 3 * desvio:
                    dentro.add(j)
                    reg.append(j)
                    fila.append(j)
            if len(reg) >= prox_ajuste:                 # re-acha o plano da região de tempos em tempos
                sel = np.array(reg)
                w = area[sel]
                p0 = (cen_f[sel] * w[:, None]).sum(0) / w.sum()
                cov = ((cen_f[sel] - p0) * w[:, None]).T @ (cen_f[sel] - p0)
                nn = np.linalg.eigh(cov)[1][:, 0]
                nr = nn if nn @ nr >= 0 else -nn
                prox_ajuste = 2 * len(reg)
        sel = np.array(reg)
        ar = float(area[sel].sum())
        if ar < area_min_frac * area_tot:
            tentado[sel] = True
            continue
        c = v[f[sel]].reshape(-1, 3)
        w = np.repeat(area[sel], 3)
        cen = (c * w[:, None]).sum(0) / w.sum()
        cov = ((c - cen) * w[:, None]).T @ (c - cen)
        nn = np.linalg.eigh(cov)[1][:, 0]
        if np.dot(nn, (n[sel] * area[sel, None]).sum(0)) < 0:
            nn = -nn
        dist = (c - cen) @ nn
        if np.sqrt((w * dist ** 2).sum() / w.sum()) > desvio:      # região curva: não é plano
            tentado[sel] = True
            continue
        # pedaço de bola ou de cilindro também cabe num plano se for pequeno: mede a "cuia" (distância ao plano que
        # cresce com o quadrado da distância ao centro, em qualquer direção) e recusa se a cuia passar do desvio
        q = (c - cen) - dist[:, None] * nn
        e1 = np.linalg.eigh(q.T @ q)[1][:, 2]
        e2 = np.cross(nn, e1)
        x, y = q @ e1, q @ e2
        A = np.stack([x * x, y * y, x * y, x, y, np.ones_like(x)], 1)
        coef = np.linalg.lstsq(A * np.sqrt(w)[:, None], dist * np.sqrt(w), rcond=None)[0]
        cuia = max(abs(coef[0]) * float((x * x).max()), abs(coef[1]) * float((y * y).max()))
        if cuia > desvio:
            tentado[sel] = True
            continue
        rotulo[sel] = len(planos)
        planos.append((nn, float(nn @ cen), ar))
    return rotulo, planos


def retificar_planos(malha, angulo_graus=12.0, desvio_mm=None, area_min_frac=0.004, forca=1.0, prender=0.05):
    """Muda malha.v no lugar. forca 0..1 (1 = vai todo para o plano). prender = quanto cada ponto resiste a sair de
    onde estava (evita ponto voar quando dois planos quase paralelos se cruzam longe). Devolve um resumo."""
    v = np.asarray(malha.v, np.float64)
    f = np.asarray(malha.f, np.int64)
    if len(f) < 8:
        return dict(planos=0, pontos_movidos=0)
    rotulo, planos = regioes_planas(v, f, angulo_graus, desvio_mm, area_min_frac)
    if not planos:
        return dict(planos=0, pontos_movidos=0)
    # planos de cada ponto (pelas faces em volta)
    fv = f[rotulo >= 0].ravel()
    pr = np.repeat(rotulo[rotulo >= 0], 3)
    par = np.unique(fv.astype(np.int64) * (len(planos) + 1) + pr)
    vi, pi = par // (len(planos) + 1), par % (len(planos) + 1)
    N = np.array([p[0] for p in planos])
    D = np.array([p[1] for p in planos])
    # mínimos quadrados por ponto: min Σ (n_i·x − d_i)² + prender·|x − x0|²  ->  (Σ n nᵀ + λI) x = Σ n d + λ x0
    A = np.zeros((len(v), 3, 3))
    bvec = np.zeros((len(v), 3))
    np.add.at(A, vi, N[pi][:, :, None] * N[pi][:, None, :])
    np.add.at(bvec, vi, N[pi] * D[pi][:, None])
    mexe = np.unique(vi)
    lam = prender
    A[mexe] += lam * np.eye(3)
    bvec[mexe] += lam * v[mexe]
    novo = np.linalg.solve(A[mexe], bvec[mexe][:, :, None])[:, :, 0]
    passo = float(np.ptp(v, axis=0).max())
    salto = np.linalg.norm(novo - v[mexe], axis=1)
    seguro = salto < 0.05 * passo                         # nada anda mais que 5% do tamanho do objeto
    v[mexe[seguro]] += forca * (novo[seguro] - v[mexe[seguro]])
    malha.v = v.astype(np.float32)
    return dict(planos=len(planos), pontos_movidos=int(seguro.sum()), area_plana_pct=round(100 * sum(p[2] for p in planos) /
                max(1e-9, float(_normais_faces(v, f)[1].sum())), 1))

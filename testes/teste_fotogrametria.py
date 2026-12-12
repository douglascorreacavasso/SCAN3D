# -*- coding: utf-8 -*-
"""Teste da fotogrametria contra o GABARITO feito no Blender (ferramentas/gabarito_fotogrametria_blender.py). Claude, 02/12/2026.
Mede: quantas fotos ganharam câmera; erro da posição das câmeras (mm, depois de alinhar); escala; e a forma escaneada contra a
forma real (distância média entre as superfícies em mm, nos dois sentidos) e o tamanho (L × A × P).
Uso: python teste_fotogrametria.py <pasta_do_gabarito> [n_fotos_usadas] [--altura] [--res N]"""
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from scan3d import fotogrametria as FG          # noqa: E402
from scan3d import modelagem as M               # noqa: E402


def umeyama(A, B):
    """Semelhança (s, R, T) com B ≈ s R A + T."""
    ma, mb = A.mean(0), B.mean(0)
    a, b = A - ma, B - mb
    U, S, Vt = np.linalg.svd(b.T @ a / len(A))
    D = np.eye(3)
    if np.linalg.det(U @ Vt) < 0:
        D[2, 2] = -1
    R = U @ D @ Vt
    s = np.trace(np.diag(S) @ D) / (a ** 2).sum(1).mean()
    return s, R, mb - s * R @ ma


def amostrar(v, f, n=20000, rng=np.random.default_rng(1)):
    t = v[f]
    area = 0.5 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
    k = rng.choice(len(f), n, p=area / area.sum())
    r1, r2 = np.sqrt(rng.random(n)), rng.random(n)
    return (1 - r1)[:, None] * t[k, 0] + (r1 * (1 - r2))[:, None] * t[k, 1] + (r1 * r2)[:, None] * t[k, 2]


def main():
    pasta = sys.argv[1]
    n_usar = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else None
    res = int(sys.argv[sys.argv.index("--res") + 1]) if "--res" in sys.argv else None
    gab = json.load(open(os.path.join(pasta, "cameras.json"), encoding="utf-8"))
    vistas = gab["vistas"]
    if n_usar:
        idx = np.linspace(0, len(vistas) - 1, n_usar).round().astype(int)
        vistas = [vistas[i] for i in sorted(set(idx))]
    fotos = [dict(caminho=os.path.join(pasta, "fotos", v["arquivo"]), nome=v["arquivo"][:-4]) for v in vistas]
    t0 = time.time()
    saida = os.path.join(pasta, "saida_%d" % len(fotos))
    malha, rel, cena = FG.escanear(fotos, medidas={"altura_mm": gab["altura_mm"]}, pasta_saida=saida, res=res, ao_progredir=print)
    # câmeras: alinhar as nossas com as verdadeiras (mundo do Blender, mm, Z para cima)
    nossas = {c["nome"]: np.array(c["centro_mm"]) for c in rel["cameras_mm"]}
    verd = {v["arquivo"][:-4]: np.array(v["centro"]) for v in vistas}
    nomes = [n for n in nossas if n in verd]
    A, B = np.array([nossas[n] for n in nomes]), np.array([verd[n] for n in nomes])
    s, R, T = umeyama(A, B)
    erro_cam = np.linalg.norm((s * (R @ A.T)).T + T - B, axis=1)
    dist_media = float(np.linalg.norm(B - B.mean(0), axis=1).mean())
    # forma: a nossa malha no mundo verdadeiro, contra a malha verdadeira
    verdade = M.ler_stl(os.path.join(pasta, "verdade.stl"))
    pv = amostrar(np.asarray(verdade.v, float), np.asarray(verdade.f))
    pn = amostrar((s * (R @ np.asarray(malha.v, float).T)).T + T, np.asarray(malha.f))
    from scipy.spatial import cKDTree
    d1, _ = cKDTree(pv).query(pn)      # escaneado -> verdade (sobra)
    d2, _ = cKDTree(pn).query(pv)      # verdade -> escaneado (falta)
    r = dict(gabarito=os.path.basename(pasta), fotos=len(fotos), com_camera=rel["cameras"]["fotos_com_camera"],
             erro_camera_mm_mediano=round(float(np.median(erro_cam)), 2), erro_camera_pct_da_distancia=round(100 * float(np.median(erro_cam)) / dist_media, 2),
             escala_que_faltou=round(float(s), 4), erro_reproj_px=rel["cameras"].get("ajuste", {}).get("erro_mediano_px_depois"),
             focos_px=rel["cameras"]["focos_px"], foco_verdadeiro_px=round(gab["K"][0][0], 1),
             superficie_sobra_mm_media=round(float(d1.mean()), 2), superficie_falta_mm_media=round(float(d2.mean()), 2),
             superficie_dentro_de_2mm_pct=round(100 * float((d2 < 2.0).mean()), 1),
             tamanho_escaneado_mm=rel["tamanho_mm"], tamanho_verdadeiro_mm=[round(x, 1) for x in gab["caixa_mm"]],
             grade=rel["grade"], passo_mm=rel["passo_mm"], fechada=rel["fechada"], segundos=round(time.time() - t0, 1))
    print(json.dumps(r, ensure_ascii=False, indent=1))
    json.dump(r, open(os.path.join(saida, "nota_teste.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""SCAN3D — LAÇO DE CRÍTICOS (motor genérico do VID&A: nucleo\\criticos.py + nucleo\\laco.py).

Escrito pelo Claude em 17/11/2026 (infraestrutura). Pedido do doug: ~20 críticos por programa "tacando pau" e o programa
refazendo sem parar, aprendendo, só guardando o que sobe.
- gerar(params): reconstrói os 5 robôs de gabarito (scan3d/gabaritos.py) a partir de 3 fotos sintéticas cada, com os
  parâmetros do ciclo, e mede tudo contra a forma verdadeira (ângulos que ele NÃO viu, medidas, cor, malha...);
- a Banca (21 críticos) dá a nota; calibrada antes (o gabarito contra ele mesmo dá 1 em todos);
- se subir, os parâmetros vão para DADOS\\parametros_aprendidos.json (o scan3d.reconstrucao passa a usar) e o grafo
  E:\\NERAEL_GEP\\scan3d.gep.sqlite ganha um episódio.
Uso: python -X utf8 laco_scan3d.py --ciclos 4      (para com DADOS\\laco\\PARAR.txt)
"""
import argparse
import json
import math
import os
import sys
import time

import cv2
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
PROGRAMA = os.path.dirname(AQUI)
sys.path.insert(0, PROGRAMA)
VIDA = os.environ.get("SCAN3D_VIDA_DIR", "")
if VIDA:
    sys.path.insert(0, os.path.join(VIDA, "nucleo"))
    sys.path.insert(0, VIDA)

from scan3d import gabaritos as G  # noqa: E402
from scan3d import linhas as L  # noqa: E402
from scan3d import modelagem as M  # noqa: E402
from scan3d import reconstrucao as RC  # noqa: E402
from scan3d import render as R  # noqa: E402

try:
    from nucleo.criticos import Banca, Critico  # noqa: E402
    from nucleo.laco import Laco  # noqa: E402
except ImportError:
    from criticos import Banca, Critico  # noqa: E402
    from laco import Laco  # noqa: E402

PASTA = os.path.join(PROGRAMA, "DADOS", "laco")
PARAR = os.path.join(PASTA, "PARAR.txt")
NOVAS = [(60, 25), (135, 10), (-20, 40), (200, 5)]
VISTAS = [(0, 12), (40, 15), (90, 10)]
ESPACO = {"folga_px": ("real", 0.2, 2.0), "sigma": ("real", 0.3, 1.6), "suavizar": ("inteiro", 0, 8),
          "res": ("inteiro", 80, 144), "simetria": ("bool",), "campo_continuo": ("bool",),
          "escala_por_caixa": ("bool",)}
BASE = {"folga_px": 0.75, "sigma": 0.8, "suavizar": 3, "res": 96, "simetria": True}
LADO = 384


def _verdade(nome):
    pecas = G.robo(nome, 96)
    passos = [p for _, _, ps in G.ROBOS[nome] for p in ps]
    uni, _ = M.construir({"nome": nome + "_uniao", "passos": [dict(p, op="juntar") if p.get("op") != "cortar" else p for p in passos]}, res=96)
    return pecas, uni


def medir(params):
    out = {"robos": {}}
    for nome in G.ROBOS:
        pecas, uni = _verdade(nome)
        tam = G.tamanho(pecas)
        t = time.time()
        vs = [RC.Vista(R.silhueta(pecas, y, p, LADO), R.imagem(pecas, y, p, LADO, contorno=False), y, p, nome="y%d" % y) for y, p in VISTAS]
        m, rel = RC.reconstruir(vs, altura_mm=float(tam[1]), res=int(params["res"]), simetria=bool(params["simetria"]),
                                params=dict(folga_px=params["folga_px"], sigma=params["sigma"], suavizar=int(params["suavizar"]),
                                            campo_continuo=bool(params.get("campo_continuo", False)),
                                            escala_por_caixa=bool(params.get("escala_por_caixa", False))))
        seg = time.time() - t
        novas, dists, cores = [], [], []
        for y, p in NOVAS:
            ref = R.silhueta(pecas, y, p, LADO)
            n, _ = R.fidelidade(m, ref, y, p, buscar_angulo=0)
            novas.append(n["nota_pct"])
            dists.append(n["distancia_contorno_pct"])
            a = R.imagem(pecas, y, p, LADO, contorno=False).astype(np.float32)
            b = R.imagem(m, y, p, LADO, contorno=False).astype(np.float32)
            msk = (R.silhueta(pecas, y, p, LADO) > 0)
            la, lb = cv2.cvtColor(a.astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32), cv2.cvtColor(b.astype(np.uint8), cv2.COLOR_BGR2LAB).astype(np.float32)
            cores.append(float(np.linalg.norm(la - lb, axis=2)[msk].mean() / 2.55))
        tr = np.ptp(m.v, axis=0) if len(m.v) else np.zeros(3)
        sim = 1.0
        if len(m.v):
            s1 = R.silhueta(m, 0, 0, 256)
            sim = float((s1 & s1[:, ::-1]).sum() / max(1, (s1 | s1[:, ::-1]).sum()))
        q_true = len(L.quinas(uni, 40))
        q_rec = len(L.quinas(m, 40)) if len(m.f) else 0
        out["robos"][nome] = dict(novas=novas, dist=float(np.mean(dists)), cor=float(np.mean(cores)),
                                  erro_dim=[float(abs(tr[i] - tam[i]) / tam[i]) for i in range(3)], fechada=bool(m.fechada()),
                                  volume=float(m.volume() / max(1e-6, uni.volume())), simetria=sim, segundos=seg,
                                  conferencia=float(np.mean([c["iou_pct"] for c in rel["conferencia"]])),
                                  observado=float(rel["evidencia"].get("observado_pct") or 0), quinas=float((q_rec + 1) / (q_true + 1)),
                                  triangulos=int(len(m.f)))
    return out


def alvo():
    """O gabarito contra ele mesmo: tudo perfeito."""
    r = dict(novas=[100.0] * 4, dist=0.0, cor=0.0, erro_dim=[0.0] * 3, fechada=True, volume=1.0, simetria=1.0, segundos=0.0,
             conferencia=100.0, observado=100.0, quinas=1.0, triangulos=60000)
    return {"robos": {n: dict(r) for n in G.ROBOS}}


def _media(s, chave, f=lambda x: x):
    return float(np.mean([f(r[chave]) for r in s["robos"].values()]))


def _razao(x):
    return min(x, 1 / x) if x > 0 else 0.0


def banca():
    C = []
    for i, (y, p) in enumerate(NOVAS):
        C.append(Critico("silhueta_nova_yaw%d_pitch%d" % (y, p), lambda s, a, c, i=i: (
            _media(s, "novas", lambda v: v[i]) / 100, "IoU médio num ângulo que ele não viu: %.1f%%" % _media(s, "novas", lambda v: v[i]))))
    C.append(Critico("pior_robo", lambda s, a, c: (min(np.mean(r["novas"]) for r in s["robos"].values()) / 100,
                                                    "robô mais mal reconstruído: %.1f%%" % min(np.mean(r["novas"]) for r in s["robos"].values()))))
    for i, nome in enumerate(("largura", "altura", "profundidade")):
        C.append(Critico("medida_" + nome, lambda s, a, c, i=i, nome=nome: (
            max(0.0, 1 - 4 * _media(s, "erro_dim", lambda v: v[i])), "%s errada em %.1f%%" % (nome, 100 * _media(s, "erro_dim", lambda v: v[i])))))
    C.append(Critico("pior_medida", lambda s, a, c: (max(0.0, 1 - 3 * max(max(r["erro_dim"]) for r in s["robos"].values())),
                                                      "pior medida: erro %.1f%%" % (100 * max(max(r["erro_dim"]) for r in s["robos"].values())))))
    C.append(Critico("malha_fechada", lambda s, a, c: (float(np.mean([r["fechada"] for r in s["robos"].values()])), "malha aberta não imprime")))
    C.append(Critico("contorno", lambda s, a, c: (max(0.0, 1 - _media(s, "dist") / 8), "contorno longe %.2f%% da altura" % _media(s, "dist"))))
    C.append(Critico("cor", lambda s, a, c: (max(0.0, 1 - _media(s, "cor") / 30), "diferença de cor %.1f" % _media(s, "cor"))))
    C.append(Critico("simetria", lambda s, a, c: (_media(s, "simetria"), "simetria esquerda/direita %.3f" % _media(s, "simetria"))))
    C.append(Critico("tempo", lambda s, a, c: (max(0.0, 1 - max(0.0, _media(s, "segundos") - 15) / 45), "%.1f s por robô" % _media(s, "segundos"))))
    C.append(Critico("conferencia_fotos", lambda s, a, c: (_media(s, "conferencia") / 100, "fotos x volume final %.1f%%" % _media(s, "conferencia"))))
    C.append(Critico("evidencia_observada", lambda s, a, c: (_media(s, "observado") / 100, "superfície vista por foto %.1f%%" % _media(s, "observado"))))
    C.append(Critico("quinas", lambda s, a, c: (_media(s, "quinas", _razao), "quinas vivas réplica/verdade %.2f" % _media(s, "quinas"))))
    C.append(Critico("volume", lambda s, a, c: (_media(s, "volume", _razao), "volume réplica/verdade %.2f" % _media(s, "volume"))))
    C.append(Critico("triangulos", lambda s, a, c: (float(np.mean([1.0 if 5000 <= r["triangulos"] <= 400000 else 0.3 for r in s["robos"].values()])),
                                                     "triângulos fora da faixa útil")))
    C.append(Critico("peca_fina_emo", lambda s, a, c: (max(0.0, 1 - 5 * s["robos"]["emo_like"]["erro_dim"][1]), "arco do fone (altura do EMO) erro %.1f%%" % (100 * s["robos"]["emo_like"]["erro_dim"][1]))))
    C.append(Critico("rodas_loona", lambda s, a, c: (np.mean(s["robos"]["loona_like"]["novas"]) / 100, "Loona (rodas/orelhas) %.1f%%" % np.mean(s["robos"]["loona_like"]["novas"]))))
    return Banca(C)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ciclos", type=int, default=4)
    ap.add_argument("--horas", type=float, default=None)
    a = ap.parse_args()
    os.makedirs(PASTA, exist_ok=True)
    bc = banca()
    teto = bc.calibrar(alvo(), {})
    if bc.quebrados:
        print("críticos quebrados (peso 0):", bc.quebrados, flush=True)
    print("banca: %d críticos, calibrada (todos ~1 contra o gabarito: %s)" % (len(bc.criticos), all(v >= 0.95 for v in teto.values())), flush=True)

    def gerar(params, caminho):
        caminho = os.path.splitext(caminho)[0] + ".json"
        with open(caminho, "w", encoding="utf-8") as fh:
            json.dump(dict(params=params, medidas=medir(params)), fh)
        return caminho

    def julgar(caminho):
        d = json.load(open(caminho, encoding="utf-8"))
        return bc.julgar(d["medidas"], alvo(), {})

    def registrar(params, j, subiu):
        if not subiu:
            return
        from scan3d import aprendizado as A
        A.registrar_rodada("laco_scan3d", j["nota"], [dict(nome=c["critico"], frase=c["critica"]) for c in j["criticas"][:8]],
                           os.path.join(PASTA, "melhor.json"))
        tmp = RC.ARQ_PARAMS + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(dict(parametros={k: params[k] for k in ("folga_px", "sigma", "suavizar", "campo_continuo", "escala_por_caixa") if k in params}, nota_banca=j["nota"],
                           quando=time.strftime("%Y-%m-%d %H:%M:%S"), fonte="laço de críticos (só fica o que sobe)",
                           res_sugerida=params["res"], simetria=params["simetria"]), fh, ensure_ascii=False, indent=1)
        os.replace(tmp, RC.ARQ_PARAMS)

    lc = Laco(gerar, julgar, ESPACO, PASTA, base=BASE, ext=".json", aoregistrar=registrar, meta=0.93, meta_pior=0.85)
    est = lc.rodar(ciclos=a.ciclos, horas=a.horas, parar_se=PARAR, log=lambda m: print(time.strftime("%H:%M:%S"), m, flush=True))
    m = est.get("melhor") or {}
    print("melhor nota até agora: %s (ciclo %s); pior crítico: %s" % (m.get("nota"), m.get("ciclo"), (m.get("criticas") or [{}])[0]), flush=True)
    with open(os.path.join(PASTA, "FIM_RODADA.txt"), "w", encoding="utf-8") as fh:
        fh.write(time.strftime("%Y-%m-%d %H:%M:%S"))


if __name__ == "__main__":
    main()

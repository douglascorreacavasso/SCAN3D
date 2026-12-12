# -*- coding: utf-8 -*-
"""Gera as réplicas do SCAN3D a partir das FOTOS REAIS dos robôs (pasta da ROBOFICINA) e publica na galeria de aval do CIS.
Escrito pelo Claude em 17/11/2026. Fora do Nerael. Ângulos (yaw/pitch) e alturas: estimados pelo Claude olhando as fotos
e pelas fichas técnicas da ROBOFICINA — isso está escrito em cada item.
"""
import json
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
from scan3d import contorno as C, galeria as GL, gabaritos as G, modelagem as M  # noqa: E402
from scan3d import escanear as E, reconstrucao as RC, render as R  # noqa: E402

REF = os.environ.get("SCAN3D_REFERENCIAS_DIR", os.path.join(os.path.dirname(AQUI), "DADOS", "referencias"))
SAIDA = os.path.join(os.path.dirname(AQUI), "SAIDA", "galeria")

FOTOS = [
    # id, título, arquivo, yaw, pitch, altura_mm (fonte), caixa
    ("emo_skate_1foto", "EMO no skate — 1 foto (3/4)", r"fotos_doug\emo_original_skate.png", 30, 15, 118, None),
    ("emo_tiktok_1foto", "EMO (TikTok) — 1 foto", r"fotos_doug\emo_tiktok.png", 0, 8, 118, None),
    ("eilik_branco_1foto", "Eilik branco — 1 foto (frente)", r"fotos_doug\eilik_branco.png", 10, 8, 133, None),
    ("eilik_dq_1foto", "Eilik DQ laranja — 1 foto (3/4)", r"fotos_doug\eilik_dq_laranja.png", 25, 10, 133, None),
    ("bmo_video7_1quadro", "BMO do vídeo 7 — 1 quadro, com caixa", r"quadros\v07_bmo_build\q_0253.jpg", 25, 10, 200, [195, 38, 285, 295]),
    ("loona_video5_1quadro", "Loona do vídeo 5 — 1 quadro, com caixa", r"quadros\v05_top5_pets\q_0097.jpg", 30, 10, 172, [36, 60, 276, 276]),
]


def um(id_, titulo, foto, yaw, pitch, altura, caixa):
    caminho = os.path.join(REF, foto)
    img, _ = C.ler_imagem(caminho)
    seg = C.segmentar(img, caixa=caixa)
    v = RC.Vista(seg["mascara"], img, yaw, pitch, nome=id_)
    malha, rel = RC.reconstruir([v], altura_mm=altura, res=128, nome=id_)
    rot, nomes = RC.camadas_da_malha(malha)
    malha.rotulos = rot
    pasta = os.path.join(SAIDA, id_)
    arqs = M.exportar_tudo(malha, pasta, id_, nomes_rotulos=nomes)
    nota, _ = R.fidelidade(malha, seg["mascara"], yaw, pitch, buscar_angulo=0)
    ev = rel["evidencia"]
    md = rel["medidas"]
    linhas = ["Foto: %s (ângulo suposto pelo Claude: yaw %d°, inclinação %d°; altura %d mm da ficha técnica)." % (foto, yaw, pitch, altura),
              "Recorte: confiança %.2f%s." % (seg["confianca"], ", com caixa marcada pelo Claude" if caixa else ""),
              "Bate com a própria foto: %.1f%% (é a mesma foto que ele usou; NÃO prova o outro lado)." % nota["nota_pct"],
              "Superfície: %.0f%% observada, %.0f%% inferida pelo espelho, %.0f%% desconhecida." % (ev["observado_pct"], ev["inferido_pct"], ev["desconhecido_pct"]),
              "Medidas: %.0f ± %.0f mm de largura, %.0f ± %.0f mm de profundidade." % (md["largura_mm"], md["largura_incerteza_mm"], md["profundidade_mm"], md["profundidade_incerteza_mm"]),
              "Com 1 foto a profundidade é chute (inflar). Para chegar perto de 100%, precisa de vídeo girando ou fotos de vários lados."]
    GL.publicar(id_, titulo, img, malha, linhas, {"STL": arqs["stl"], "OBJ": arqs["obj"], "DXF": arqs["dxf"]}, RC.malha_evidencia(malha))
    return dict(id=id_, nota_propria_foto=nota["nota_pct"], evidencia=ev, medidas=md, confianca_recorte=seg["confianca"])


def escaneamento_gabarito():
    pecas = G.robo("emo_like")
    tam = G.tamanho(pecas)
    frs = [R.imagem(pecas, a, 12, 400, contorno=False) for a in range(0, 400, 10)]
    pasta = os.path.join(SAIDA, "escaneado_gabarito_emo")
    malha, rel = E.escanear(frs, pasta, altura_mm=float(tam[1]), caixa=[20, 20, 360, 360], n_chaves=12, res=128)
    linhas = ["Vídeo sintético: robô de gabarito parecido com o EMO girando 360° (forma verdadeira conhecida).",
              "Volta achada sozinha: %s." % rel["angulos"],
              "Fidelidade nos quadros-chave: %.1f%%." % rel["fidelidade_media_pct"],
              "Medidas: %.0f × %.0f × %.0f mm (verdade %.0f × %.0f × %.0f)." % tuple(list(np.ptp(malha.v, axis=0)) + list(tam)),
              "Superfície: %.0f%% observada, %.0f%% inferida, %.0f%% desconhecida." % (rel["evidencia"]["observado_pct"], rel["evidencia"]["inferido_pct"], rel["evidencia"]["desconhecido_pct"])]
    GL.publicar("escaneado_gabarito_emo", "Escaneamento por vídeo girando (gabarito EMO)", frs[3], malha, linhas,
                {"STL": os.path.join(pasta, "escaneado.stl"), "OBJ": os.path.join(pasta, "escaneado.obj"), "DXF quinas": os.path.join(pasta, "escaneado_quinas.dxf")},
                RC.malha_evidencia(malha))
    return dict(id="escaneado_gabarito_emo", fidelidade=rel["fidelidade_media_pct"], evidencia=rel["evidencia"], medidas=rel["medidas"])


if __name__ == "__main__":
    out = []
    for f in FOTOS:
        try:
            out.append(um(*f))
        except Exception as ex:
            out.append(dict(id=f[0], erro="%s: %s" % (type(ex).__name__, ex)))
        print(json.dumps(out[-1], ensure_ascii=False), flush=True)
    out.append(escaneamento_gabarito())
    print(json.dumps(out[-1], ensure_ascii=False), flush=True)
    json.dump(out, open(os.path.join(SAIDA, "galeria_resumo.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

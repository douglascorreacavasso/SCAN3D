# -*- coding: utf-8 -*-
"""SCAN3D — BATERIA DE ATAQUES (entradas ruins, quebradas ou maldosas). Escrito pelo Claude em 17/11/2026.
Passa quando o programa recusa com mensagem clara (ValueError / FileNotFoundError) ou devolve algo são; reprova se
quebrar com outro erro, travar, escrever fora da pasta ou estourar memória.
Uso: python -X utf8 bateria_ataques.py [pasta_relatorio]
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
import psutil  # noqa: E402

from scan3d import contorno as C, escanear as E, ficha as F, linhas as L, modelagem as M  # noqa: E402
from scan3d import rastreio as RA, reconstrucao as RC, render as R  # noqa: E402

OK_ERROS = (ValueError, FileNotFoundError)
TMP = tempfile.mkdtemp(prefix="scan3d_ataques_")
proc = psutil.Process()
resultados = []


def caso(nome, fn, espera="recusa_ou_ok", checar=None):
    t = time.time()
    rss0 = proc.memory_info().rss
    try:
        r = fn()
        ok = True if checar is None else bool(checar(r))
        res = "ok" if ok else "resultado errado"
    except OK_ERROS as ex:
        ok, res = True, "recusou: %s" % str(ex)[:120]
    except Exception as ex:
        ok, res = False, "QUEBROU: %s: %s" % (type(ex).__name__, str(ex)[:160])
    dt = time.time() - t
    mem = (proc.memory_info().rss - rss0) / 2 ** 20
    if dt > 120:
        ok, res = False, res + " (lento demais: %.0f s)" % dt
    resultados.append(dict(caso=nome, passou=ok, resultado=res, segundos=round(dt, 2), memoria_mb=round(mem, 1)))
    print(("OK  " if ok else "FALHA ") + nome + " -> " + res, flush=True)


def arq(nome, dados):
    p = os.path.join(TMP, nome)
    with open(p, "wb") as fh:
        fh.write(dados)
    return p


def png(img):
    return cv2.imencode(".png", img)[1].tobytes()


bom = np.full((200, 200, 3), 240, np.uint8)
cv2.circle(bom, (100, 100), 60, (40, 90, 200), -1)
P_BOM = arq("bom.png", png(bom))

# ---------------------------------------------------------------- imagem / contorno
caso("imagem inexistente", lambda: C.segmentar(os.path.join(TMP, "nao_existe.png")))
caso("arquivo vazio", lambda: C.segmentar(arq("vazio.png", b"")))
caso("png quebrado", lambda: C.segmentar(arq("quebrado.png", png(bom)[:60])))
caso("texto com extensão png", lambda: C.segmentar(arq("texto.png", b"isto nao e imagem" * 50)))
caso("imagem 1x1", lambda: C.segmentar(np.zeros((1, 1, 3), np.uint8)))
caso("imagem 8x8", lambda: C.segmentar(np.zeros((8, 8, 3), np.uint8)), checar=lambda r: r["mascara"].shape == (8, 8))
caso("toda preta", lambda: C.segmentar(np.zeros((120, 160, 3), np.uint8)), checar=lambda r: "mascara" in r)
caso("toda branca", lambda: C.segmentar(np.full((120, 160, 3), 255, np.uint8)), checar=lambda r: "mascara" in r)
caso("ruído puro", lambda: C.segmentar(np.random.default_rng(0).integers(0, 255, (240, 320, 3), dtype=np.uint8)), checar=lambda r: "mascara" in r)
caso("cinza 16 bits", lambda: C.segmentar((np.random.default_rng(1).random((100, 100)) * 65535).astype(np.uint16)), checar=lambda r: "mascara" in r)
caso("float com NaN", lambda: C.segmentar(np.full((50, 50, 3), np.nan, np.float32)))
rgba = np.zeros((120, 120, 4), np.uint8)
cv2.circle(rgba, (60, 60), 40, (10, 200, 10, 255), -1)
caso("PNG transparente usa o alfa", lambda: C.segmentar(rgba), checar=lambda r: abs(r["area_frac"] - math.pi * 40 ** 2 / 120 ** 2) < 0.03)
caso("caixa fora da imagem", lambda: C.segmentar(P_BOM, caixa=[5000, 5000, 10, 10]), checar=lambda r: "mascara" in r)
caso("caixa negativa", lambda: C.segmentar(P_BOM, caixa=[-50, -50, -10, -10]), checar=lambda r: "mascara" in r)
caso("ponto fora da imagem", lambda: C.segmentar(P_BOM, ponto=(-999, 99999)), checar=lambda r: "mascara" in r)
caso("caminho com acento e espaço", lambda: C.segmentar(arq("ação robô ç.png", png(bom))), checar=lambda r: r["area_frac"] > 0.2)
caso("pasta no lugar da imagem", lambda: C.segmentar(TMP))
caso("nome reservado do Windows (CON)", lambda: C.segmentar("CON"))
caso("imagem 60 megapixels (gigante, recusa ou reduz)", lambda: C.segmentar(np.zeros((6000, 10000, 3), np.uint8)), checar=lambda r: "mascara" in r)

# ---------------------------------------------------------------- rastreio
caso("vídeo inexistente", lambda: RA.rastrear(os.path.join(TMP, "x.mp4")))
caso("vídeo com bytes de lixo", lambda: RA.rastrear(arq("lixo.mp4", os.urandom(5000))))
os.makedirs(os.path.join(TMP, "pasta_vazia"), exist_ok=True)
caso("pasta de quadros vazia", lambda: RA.rastrear(os.path.join(TMP, "pasta_vazia")))
caso("lista vazia", lambda: RA.rastrear([]))
caso("um quadro só", lambda: RA.rastrear([bom], caixa=[40, 40, 120, 120]), checar=lambda r: len(r) == 1)
caso("caixa de 1 px", lambda: RA.rastrear([bom, bom], caixa=[10, 10, 1, 1]))
caso("quadros de tamanhos diferentes", lambda: RA.rastrear([bom, cv2.resize(bom, (333, 111)), bom], caixa=[40, 40, 120, 120]), checar=lambda r: len(r) == 3)
caso("max_quadros absurdo (teto)", lambda: list(RA.quadros([bom] * 3, max_quadros=10 ** 12)), checar=lambda r: len(r) == 3)
caso("mapa de calor com 1 quadro", lambda: RA.mapa_calor([bom]))

# ---------------------------------------------------------------- linhas
caso("linhas em imagem lisa", lambda: L.pontos_de_fuga(np.full((100, 100, 3), 128, np.uint8)), checar=lambda r: isinstance(r[0], list))
caso("elipses em ruído", lambda: L.elipses(np.random.default_rng(2).integers(0, 255, (200, 200, 3), dtype=np.uint8)), checar=lambda r: isinstance(r, list))
caso("simetria de máscara vazia", lambda: L.eixo_de_simetria(np.zeros((50, 50), np.uint8)), checar=lambda r: r["x"] is None)
caso("quinas de malha vazia", lambda: L.quinas(M.Malha(np.zeros((0, 3)), np.zeros((0, 3)))), checar=lambda r: len(r) == 0)

# ---------------------------------------------------------------- modelagem
caso("receita sem passos", lambda: M.construir({"passos": []}))
caso("receita com 501 passos", lambda: M.construir({"passos": [{"forma": "esfera", "raio": 1}] * 501}))
caso("forma desconhecida", lambda: M.construir({"passos": [{"forma": "dragao", "raio": 3}]}))
caso("raio negativo", lambda: M.construir({"passos": [{"forma": "esfera", "raio": -5}]}), checar=lambda r: True)
caso("centro com NaN", lambda: M.construir({"passos": [{"forma": "esfera", "centro": [float("nan"), 0, 0], "raio": 5}]}))
caso("centro infinito", lambda: M.construir({"passos": [{"forma": "esfera", "centro": [float("inf"), 0, 0], "raio": 5}]}))
caso("res 10 bilhões (teto 256)", lambda: M.construir({"passos": [{"forma": "esfera", "raio": 5}]}, res=10 ** 10), checar=lambda r: max(r[1].forma) <= 260)
caso("res zero (mínimo 16)", lambda: M.construir({"passos": [{"forma": "esfera", "raio": 5}]}, res=0), checar=lambda r: min(r[1].forma) >= 16)
caso("oco maior que o objeto", lambda: M.exportar_tudo(M.construir({"passos": [{"forma": "esfera", "raio": 5}, {"oco": 50}]})[0], TMP, "oco"))
caso("só cortar sem juntar", lambda: M.construir({"passos": [{"forma": "esfera", "raio": 5, "op": "cortar"}]}))
caso("tamanho de caixa com texto", lambda: M.construir({"passos": [{"forma": "caixa", "tamanho": "grande"}]}))
caso("perfil de torno com 1 ponto", lambda: M.construir({"passos": [{"forma": "torno", "perfil": [[5, 0]]}]}))
caso("inflar sem máscara", lambda: M.construir({"passos": [{"forma": "inflar", "largura": 10, "profundidade": 5}]}))
caso("extrudar png inexistente", lambda: M.construir({"passos": [{"forma": "extrudar", "png": os.path.join(TMP, "nada.png"), "largura": 10, "profundidade": 5}]}))
caso("STL vazio", lambda: M.ler_stl(arq("vazio.stl", b"")))
caso("STL cortado", lambda: M.ler_stl(arq("cortado.stl", b"x" * 80 + (10 ** 6).to_bytes(4, "little") + b"y" * 100)))
caso("STL com NaN", lambda: M.ler_stl(arq("nan.stl", b"x" * 80 + (1).to_bytes(4, "little") + np.full(12, np.nan, "<f4").tobytes() + b"\0\0")))
caso("DXF de lixo", lambda: M.ler_dxf_2d(arq("lixo.dxf", os.urandom(3000))), checar=lambda r: isinstance(r, list))
caso("DXF com números absurdos", lambda: M.ler_dxf_2d(arq("abs.dxf", b"0\nCIRCLE\n10\n1e308\n20\nnan\n40\n-5\n0\nEOF\n")), checar=lambda r: isinstance(r, list))
caso("exportar malha vazia", lambda: M.exportar_tudo(M.Malha(np.zeros((0, 3)), np.zeros((0, 3))), TMP, "vazia"))
caso("nome de arquivo com ../ e CON", lambda: M.exportar_tudo(M.construir({"nome": "../../CON", "passos": [{"forma": "esfera", "raio": 5}]})[0],
                                                               TMP, M._nome_seguro("../../CON")), checar=lambda r: all(os.path.dirname(v) == TMP for v in r.values()))

# ---------------------------------------------------------------- ficha / reconstrução / escanear
caso("ficha sem peças", lambda: F.processar({"robo": "x", "pecas": []}, os.path.join(TMP, "f1")))
caso("ficha com 201 peças", lambda: F.processar({"robo": "x", "pecas": [{"nome": "p", "passos": [{"forma": "esfera", "raio": 1}]}] * 201}, os.path.join(TMP, "f2")))
caso("ficha com nome de peça maldoso", lambda: F.processar({"robo": "..\\..\\x", "pecas": [{"nome": "..\\..\\..\\Windows\\a", "passos": [{"forma": "esfera", "raio": 5}], "res": 32}]},
                                                            os.path.join(TMP, "f3")),
     checar=lambda r: all(os.path.dirname(os.path.abspath(os.path.join(TMP, "f3", f))) == os.path.abspath(os.path.join(TMP, "f3")) for f in os.listdir(os.path.join(TMP, "f3"))))
caso("ficha com foto inexistente (vista falha, resto sai)", lambda: F.processar({"robo": "y", "pecas": [{"nome": "p", "passos": [{"forma": "esfera", "raio": 5}], "res": 32}],
                                                                                 "vistas": [{"nome": "v", "imagem": os.path.join(TMP, "nada.png")}]}, os.path.join(TMP, "f4")),
     checar=lambda r: "erro" in r["vistas"][0])
caso("cor da peça inválida", lambda: F.cor_rgb("#zzzzzz"), checar=lambda r: r == [200, 200, 205])
caso("GLB inválido", lambda: F.ler_glb(arq("x.glb", b"glTF" + os.urandom(40))))
caso("vista com máscara vazia", lambda: RC.Vista(np.zeros((50, 50), np.uint8)))
caso("reconstruir sem vistas", lambda: RC.reconstruir([]))
caso("reconstruir 65 vistas", lambda: RC.reconstruir([RC.Vista(np.pad(np.ones((20, 20), np.uint8), 10))] * 65))
caso("altura negativa", lambda: RC.reconstruir([RC.Vista(np.pad(np.ones((20, 20), np.uint8), 10))], altura_mm=-5))
caso("fotos que não concordam (volume some)", lambda: RC.reconstruir([RC.Vista(np.pad(np.ones((40, 4), np.uint8), ((5, 5), (2, 50))), yaw=0),
                                                                     RC.Vista(np.pad(np.ones((4, 40), np.uint8), ((50, 2), (5, 5))), yaw=90)], ajustar=False),
     checar=lambda r: True)
caso("fidelidade com referência vazia", lambda: R.fidelidade(M.construir({"passos": [{"forma": "esfera", "raio": 5}]}, res=32)[0], np.zeros((60, 60), np.uint8)))
caso("escanear lista vazia", lambda: E.escanear([], os.path.join(TMP, "e1")))
caso("escanear 2 quadros iguais", lambda: E.escanear([bom, bom], os.path.join(TMP, "e2"), caixa=[30, 30, 140, 140], res=48, n_chaves=2), checar=lambda r: len(r[0].f) > 0)

# ---------------------------------------------------------------- relatório
passou = sum(r["passou"] for r in resultados)
print("\nRESULTADO: %d de %d passaram" % (passou, len(resultados)), flush=True)
pasta = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, "resultados")
os.makedirs(pasta, exist_ok=True)
with open(os.path.join(pasta, "bateria_ataques.json"), "w", encoding="utf-8") as fh:
    json.dump(dict(quando=time.strftime("%Y-%m-%d %H:%M:%S"), passou=passou, total=len(resultados), casos=resultados), fh, ensure_ascii=False, indent=1)

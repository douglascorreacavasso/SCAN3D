# -*- coding: utf-8 -*-
"""SCAN3D — robôs de GABARITO (forma conhecida) para medir a visão e a reconstrução com nota de verdade.

Escrito pelo Claude em 17/11/2026 (infraestrutura). São formas parecidas com os robôs dos vídeos (EMO, Eilik, WALL-E,
Loona, BMO), feitas pelo próprio motor. NÃO são as réplicas da ROBOFICINA: servem só como prova com resposta certa.
"""
import numpy as np

from . import modelagem as M

ROBOS = {
    "emo_like": [
        ("cabeca", "#2b2d33", [{"forma": "caixa", "centro": [0, 78, 0], "tamanho": [86, 62, 66], "raio_canto": 16}]),
        ("fone", "#3a3d55", [{"forma": "toro", "centro": [0, 82, 0], "raio_maior": 44, "raio_menor": 4, "rot": [90, 0, 0]},
                             {"forma": "caixa", "centro": [0, 40, 0], "tamanho": [120, 70, 120], "op": "cortar"}]),
        ("tela", "#0d0f12", [{"forma": "caixa", "centro": [0, 78, 31], "tamanho": [62, 42, 6], "raio_canto": 5}]),
        ("pernas", "#2b2d33", [{"forma": "caixa", "centro": [-20, 30, 0], "tamanho": [16, 40, 22], "raio_canto": 3},
                               {"forma": "caixa", "centro": [20, 30, 0], "tamanho": [16, 40, 22], "raio_canto": 3}]),
        ("skate", "#4a4d57", [{"forma": "caixa", "centro": [0, 6, 0], "tamanho": [160, 8, 60], "raio_canto": 4}]),
    ],
    "eilik_like": [
        ("corpo", "#f2f4f4", [{"forma": "esfera", "centro": [0, 40, 0], "raio": 34, "escala": [1, 1.15, 0.95]}]),
        ("cabeca", "#f2f4f4", [{"forma": "esfera", "centro": [0, 100, 0], "raio": 36, "escala": [1.1, 0.9, 1]}]),
        ("rosto", "#15181a", [{"forma": "esfera", "centro": [0, 100, 22], "raio": 24, "escala": [1.1, 0.75, 0.6]}]),
        ("bracos", "#9fd3cf", [{"forma": "capsula", "a": [-36, 55, 0], "b": [-44, 25, 6], "raio": 8},
                               {"forma": "capsula", "a": [36, 55, 0], "b": [44, 25, 6], "raio": 8}]),
        ("base", "#e9ecec", [{"forma": "cilindro", "centro": [0, 4, 0], "raio": 44, "altura": 8, "raio_canto": 2}]),
    ],
    "walle_like": [
        ("corpo", "#c9a24a", [{"forma": "caixa", "centro": [0, 45, 0], "tamanho": [60, 50, 50], "raio_canto": 3}]),
        ("esteiras", "#4b4b4b", [{"forma": "capsula", "a": [-38, 18, -26], "b": [-38, 18, 26], "raio": 16},
                                 {"forma": "capsula", "a": [38, 18, -26], "b": [38, 18, 26], "raio": 16}]),
        ("pescoco", "#777777", [{"forma": "cilindro", "centro": [0, 80, 0], "raio": 5, "altura": 22}]),
        ("olhos", "#6f6f78", [{"forma": "cilindro", "centro": [-13, 98, 4], "raio": 11, "altura": 22, "rot": [90, 0, 0]},
                              {"forma": "cilindro", "centro": [13, 98, 4], "raio": 11, "altura": 22, "rot": [90, 0, 0]}]),
    ],
    "loona_like": [
        ("corpo", "#f4f1ea", [{"forma": "esfera", "centro": [0, 70, 0], "raio": 62, "escala": [1, 0.95, 1.1]}]),
        ("tela", "#111214", [{"forma": "esfera", "centro": [0, 78, 48], "raio": 30, "escala": [1.3, 0.8, 0.5]}]),
        ("orelhas", "#f4f1ea", [{"forma": "cone", "centro": [-34, 132, 0], "raio_base": 16, "raio_topo": 3, "altura": 36, "rot": [0, 0, 20]},
                                {"forma": "cone", "centro": [34, 132, 0], "raio_base": 16, "raio_topo": 3, "altura": 36, "rot": [0, 0, -20]}]),
        ("rodas", "#2d2d2d", [{"forma": "cilindro", "centro": [-56, 18, 0], "raio": 18, "altura": 14, "rot": [0, 0, 90]},
                              {"forma": "cilindro", "centro": [56, 18, 0], "raio": 18, "altura": 14, "rot": [0, 0, 90]}]),
    ],
    "bmo_like": [
        ("corpo", "#6fd0bb", [{"forma": "caixa", "centro": [0, 70, 0], "tamanho": [80, 104, 52], "raio_canto": 6}]),
        ("tela", "#c8f0da", [{"forma": "caixa", "centro": [0, 92, 25], "tamanho": [58, 40, 4], "raio_canto": 3}]),
        ("bracos", "#4bb3a0", [{"forma": "capsula", "a": [-42, 60, 0], "b": [-52, 30, 8], "raio": 5},
                               {"forma": "capsula", "a": [42, 60, 0], "b": [52, 30, 8], "raio": 5}]),
        ("pernas", "#4bb3a0", [{"forma": "capsula", "a": [-18, 18, 4], "b": [-22, 4, 14], "raio": 6},
                               {"forma": "capsula", "a": [18, 18, 4], "b": [22, 4, 14], "raio": 6}]),
    ],
}

_cache = {}


def robo(nome, res=96):
    """Lista de malhas coloridas (uma por peça) do robô de gabarito."""
    k = (nome, res)
    if k not in _cache:
        out = []
        for peca, cor, passos in ROBOS[nome]:
            m, _ = M.construir({"nome": peca, "passos": passos}, res=res, suavizar=2)
            h = cor.lstrip("#")
            m.cores = np.tile(np.uint8([int(h[i:i + 2], 16) for i in (0, 2, 4)]), (len(m.v), 1))
            out.append(m)
        _cache[k] = out
    return _cache[k]


def tamanho(malhas):
    V = np.concatenate([m.v for m in malhas])
    return np.ptp(V, axis=0)

# -*- coding: utf-8 -*-
"""SCAN3D: passa o aval do doug (tela de aval do CIS, itens _robos3d/...) para o grafo scan3d.gep. Leve; roda pelo executor.
Escrito pelo Claude em 18/11/2026. Idempotente (o mesmo aval não entra duas vezes)."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scan3d import aprendizado as A  # noqa: E402
from scan3d import minerar as MI  # noqa: E402

n = A.aprender_do_aval()
print(time.strftime("%Y-%m-%d %H:%M:%S"), "avals novos do doug passados para o grafo:", n, flush=True)
print(time.strftime("%Y-%m-%d %H:%M:%S"), "regras, fórmulas e receitas mineradas:", MI.minerar(), flush=True)

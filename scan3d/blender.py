# -*- coding: utf-8 -*-
"""SCAN3D — PONTE COM O BLENDER 2.93 (código aberto), sem janela.

Escrito pelo Claude em 17/11/2026 (infraestrutura). O doug pediu para usar o motor do Blender por dentro em vez de
reinventar: refazer malha (remesh por voxel), suavizar, reduzir triângulos, dar espessura (solidify), conferir se imprime
(arestas não-manifold e buracos, como a caixa 3D Print), exportar STL/OBJ/GLB/FBX/PLY/DXF e desenhar com o Cycles
(placa de vídeo se houver, senão o processador). Se o Blender não estiver no PC, o resto do SCAN3D continua igual.
"""
import json
import os
import subprocess
import tempfile

BLENDER = os.environ.get("SCAN3D_BLENDER", r"D:\PRogramas e Cracks\BlenderPortable\App\Blender64\blender.exe")
DENTRO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_blender_dentro.py")


def disponivel():
    return os.path.isfile(BLENDER)


def rodar(entrada, pasta, nome="blender", operacoes=(), exportar=("stl", "glb"), render_yaws=(), pitch=15, lado=640,
          amostras=24, tempo_max=900):
    """operacoes: [{"tipo": "remesh", "voxel_mm": 1.0}, {"tipo": "suavizar", "voltas": 10}, {"tipo": "reduzir", "fracao": 0.5},
    {"tipo": "espessura", "mm": 2}]. Devolve o dict de resposta (ok, impressao, arquivos, renders, render_dispositivo)."""
    if not disponivel():
        raise FileNotFoundError("Blender não encontrado em %s (defina SCAN3D_BLENDER)" % BLENDER)
    if not os.path.isfile(entrada):
        raise FileNotFoundError("entrada não encontrada: %s" % entrada)
    tmp = tempfile.mkdtemp(prefix="scan3d_blender_")
    ped = os.path.join(tmp, "pedido.json")
    resp = os.path.join(tmp, "resposta.json")
    json.dump(dict(entrada=os.path.abspath(entrada), pasta=os.path.abspath(pasta), nome=nome, operacoes=list(operacoes),
                   exportar=list(exportar), render_yaws=list(render_yaws), pitch=pitch, lado=lado, amostras=amostras, resposta=resp),
              open(ped, "w", encoding="utf-8"), ensure_ascii=False)
    p = subprocess.run([BLENDER, "-b", "--factory-startup", "--python", DENTRO, "--", ped], capture_output=True, text=True,
                       timeout=tempo_max, encoding="utf-8", errors="replace",
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if not os.path.isfile(resp):
        raise RuntimeError("o Blender não respondeu (código %s): %s" % (p.returncode, (p.stderr or p.stdout)[-600:]))
    return json.load(open(resp, encoding="utf-8"))

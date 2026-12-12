# -*- coding: utf-8 -*-
"""SCAN3D — liga e conversa com o Blender que fica aberto por trás (sem janela) para a aba Modelar.

Escrito pelo Claude em 01/12/2026. Um Blender só por janela do SCAN3D; se cair, é religado no próximo pedido
(o estado das peças se perde nesse caso, por isso a janela guarda o projeto em arquivo de tempos em tempos).
"""
import json
import os
import socket
import subprocess
import threading
import time

from .blender import BLENDER

DENTRO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "blender_servidor.py")
PORTA = int(os.environ.get("SCAN3D_BLENDER_PORTA", "8842"))
_trava = threading.Lock()
_estado = {"proc": None, "sock": None, "arq": None}


def _ligar():
    if not os.path.isfile(BLENDER):
        raise FileNotFoundError("Blender não encontrado em %s" % BLENDER)
    p = _estado["proc"]
    if p is None or p.poll() is not None:
        _estado["proc"] = subprocess.Popen([BLENDER, "-b", "--factory-startup", "--python", DENTRO, "--", str(PORTA)],
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    fim = time.time() + 60
    while time.time() < fim:
        try:
            s = socket.create_connection(("127.0.0.1", PORTA), timeout=120)
            _estado["sock"], _estado["arq"] = s, s.makefile("rwb")
            return
        except OSError:
            time.sleep(0.5)
    raise RuntimeError("o Blender não respondeu em 60 s")


def pedir(d, tentativas=2):
    with _trava:
        for k in range(tentativas):
            try:
                if _estado["arq"] is None:
                    _ligar()
                f = _estado["arq"]
                f.write((json.dumps(d) + "\n").encode("utf-8"))
                f.flush()
                linha = f.readline()
                if not linha:
                    raise ConnectionError("o Blender fechou a conexão")
                return json.loads(linha.decode("utf-8"))
            except (OSError, ConnectionError, ValueError):
                _estado["arq"] = _estado["sock"] = None
                if k == tentativas - 1:
                    raise
        return {"ok": False, "erro": "sem resposta"}


def desligar():
    try:
        if _estado["arq"] is not None:
            pedir({"op": "sair"}, tentativas=1)
    except Exception:
        pass
    p = _estado["proc"]
    if p is not None and p.poll() is None:
        p.terminate()
    _estado.update(proc=None, sock=None, arq=None)

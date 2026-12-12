"""Proteção de sessão e persistência atômica, sem dependências externas."""
import json
import os
import re
import tempfile
import threading
from pathlib import Path


class SessaoOcupada(ValueError):
    pass


class Reservas:
    def __init__(self):
        self._lock = threading.Lock()
        self._ativas = set()

    def reservar(self, sid):
        if not isinstance(sid, str) or not re.fullmatch(r'[A-Za-z0-9_]{1,80}', sid):
            raise ValueError('identificador de sessão inválido')
        with self._lock:
            if sid in self._ativas:
                raise SessaoOcupada('sessão ocupada; aguarde a tarefa atual')
            self._ativas.add(sid)

    def liberar(self, sid):
        with self._lock:
            self._ativas.discard(sid)


def gravar_json(caminho, dados):
    """Escreve no mesmo diretório e substitui somente após concluir a gravação."""
    caminho = Path(caminho)
    temporario = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=caminho.parent,
                                         prefix='.sessao_', delete=False) as f:
            temporario = Path(f.name)
            json.dump(dados, f, ensure_ascii=False, indent=1, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporario, caminho)
    finally:
        if temporario is not None:
            temporario.unlink(missing_ok=True)


def pedido_local(headers, porta, post=False):
    """Bloqueia Host externo, origem cruzada e POST sem JSON."""
    hosts = {f'127.0.0.1:{porta}', f'localhost:{porta}'}
    if porta == 80:
        hosts.update({'127.0.0.1', 'localhost'})
    host = headers.get('Host', '').lower()
    if host not in hosts:
        return False
    origem = headers.get('Origin')
    if origem is not None and origem != f'http://{host}':
        return False
    if headers.get('Sec-Fetch-Site') in ('cross-site', 'same-site'):
        return False
    if post and headers.get('Content-Type', '').split(';', 1)[0].strip().lower() != 'application/json':
        return False
    return True

"""Regras de qualidade compartilhadas pelo laço e pela interface do SCAN3D."""
import json
import math
from pathlib import Path


def percentual(nota):
    if not isinstance(nota, dict):
        return None
    valor = nota.get('dentro_pct')
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    return float(valor) if math.isfinite(valor) and 0 <= valor <= 100 else None


def meta_atingida(notas, casos, meta=100.0):
    """Nenhum caso ausente ou sem nota pode contar como aprovação."""
    casos = tuple(casos)
    if not casos or len(set(casos)) != len(casos):
        return False
    if percentual({'dentro_pct': meta}) is None:
        return False
    return all((p := percentual(notas.get(c))) is not None and p >= meta for c in casos)


def sem_regressao(antes, depois):
    """Não permite queda na cobertura medida em casos de controle."""
    a, b = percentual(antes), percentual(depois)
    return a is not None and b is not None and b >= a


def estado_historico(raiz):
    """Leitura local somente; não certifica execução ou calibração atual."""
    caminho = Path(raiz) / 'DADOS' / 'laco_professor' / 'estado.json'
    if not caminho.is_file():
        return {'estado': 'sem_dados', 'notas': {}, 'homologado': False}
    try:
        if caminho.stat().st_size > 2 * 1024 * 1024:
            raise ValueError('estado excede limite')
        dados = json.loads(caminho.read_text(encoding='utf-8'))
        notas = dados['notas']
        if not isinstance(notas, dict):
            raise ValueError('notas inválidas')
        return {'estado': 'historico', 'notas': {k: percentual(v) for k, v in notas.items()},
                'ciclos': dados.get('ciclos'), 'aceitos': dados.get('aceitos'), 'homologado': False}
    except (OSError, ValueError, TypeError, KeyError):
        return {'estado': 'invalido', 'notas': {}, 'homologado': False}

import numpy as np
import math

def matriz_vista(yaw=0.0, pitch=0.0, roll=0.0):
    """Leva coordenadas do objeto (X dir, Y cima, Z frente) para a câmera (x dir, y cima, z para a câmera)."""
    a, b, c = math.radians(yaw), math.radians(pitch), math.radians(roll)
    Ry = np.array([[math.cos(a), 0, -math.sin(a)], [0, 1, 0], [math.sin(a), 0, math.cos(a)]])
    Rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    Rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Rz @ Rx @ Ry

def projetar(v, yaw=0.0, pitch=0.0, roll=0.0, foco_rel=None):
    """Vértices -> (u, v, profundidade) em unidades do objeto, y da imagem para baixo. foco_rel = distância da câmera
    em múltiplos do tamanho do objeto (None = ortográfica)."""
    R = matriz_vista(yaw, pitch, roll)
    c = v.mean(0) if len(v) else np.zeros(3)
    p = (v - c) @ R.T
    if foco_rel:
        tam = float(np.ptp(v, axis=0).max()) or 1.0
        d = foco_rel * tam
        s = d / np.maximum(d - p[:, 2], 1e-3)
        return np.stack([p[:, 0] * s, -p[:, 1] * s, p[:, 2]], 1)
    return np.stack([p[:, 0], -p[:, 1], p[:, 2]], 1)

def _encaixar(uv, lado, margem=0.08, caixa=None):
    """Escala uv para caber num quadro lado x lado (ou numa caixa x, y, w, h)."""
    mn, mx = uv[:, :2].min(0), uv[:, :2].max(0)
    tam = np.maximum(mx - mn, 1e-9)
    if caixa is None:
        W = H = lado
        s = (1 - 2 * margem) * lado / tam.max()
        off = np.array([W, H]) / 2 - s * (mn + mx) / 2
        return uv[:, :2] * s + off, (W, H), s, off
    x, y, w, h = caixa
    s = h / tam[1]
    off = np.array([x + w / 2, y + h / 2]) - s * (mn + mx) / 2
    return uv[:, :2] * s + off, None, s, off

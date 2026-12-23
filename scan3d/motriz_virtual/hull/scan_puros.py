import numpy as np
import math
_P={"folga_px":0.0}

def matriz_vista(yaw=0.0, pitch=0.0, roll=0.0):
    """Leva coordenadas do objeto (X dir, Y cima, Z frente) para a câmera (x dir, y cima, z para a câmera)."""
    a, b, c = math.radians(yaw), math.radians(pitch), math.radians(roll)
    Ry = np.array([[math.cos(a), 0, -math.sin(a)], [0, 1, 0], [math.sin(a), 0, math.cos(a)]])
    Rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    Rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Rz @ Rx @ Ry

class Vista:
    def __init__(self, mascara, imagem=None, yaw=0.0, pitch=0.0, yaw_aproximado=False, nome="vista", espelho=False, foco_px=None):
        m = (np.asarray(mascara) > 0).astype(np.uint8)
        if m.ndim != 2 or m.sum() < 20:
            raise ValueError("vista '%s' sem silhueta (máscara vazia)" % nome)
        self.mascara = m
        self.imagem = imagem
        self.yaw, self.pitch = float(yaw), float(pitch)
        self.yaw_aproximado = bool(yaw_aproximado)
        self.nome = nome
        self.espelho = espelho
        # (18/11) câmera com PERSPECTIVA: foco em px (dos pontos de fuga, do campo de visão do celular ou informado).
        # None = câmera "fraca" (sem perspectiva), como antes.
        self.foco_px = float(foco_px) if foco_px else None
        ys, xs = np.nonzero(m)
        self.caixa = [xs.min(), ys.min(), xs.max() - xs.min() + 1, ys.max() - ys.min() + 1]
        self.s = 1.0
        self.cu = xs.min() + self.caixa[2] / 2.0
        self.cv = ys.min() + self.caixa[3] / 2.0
        self.dt_fora = None

    def espelhada(self):
        """Vista virtual do outro lado (simetria esquerda/direita): yaw -> -yaw e imagem espelhada."""
        v = Vista(self.mascara[:, ::-1].copy(), None if self.imagem is None else self.imagem[:, ::-1].copy(),
                  -self.yaw, self.pitch, self.yaw_aproximado, self.nome + "_espelho", True, self.foco_px)
        W = self.mascara.shape[1]
        v.s, v.cu, v.cv = self.s, W - self.cu, self.cv
        return v

    def projetar(self, P):
        R = matriz_vista(self.yaw, self.pitch).astype(np.float32)
        q = P @ R.T
        if self.foco_px:
            D = self.foco_px / max(self.s, 1e-9)                 # distância da câmera ao centro do objeto (mm)
            fator = D / np.maximum(D - q[:, 2], 0.05 * D)       # o que está mais perto da câmera aparece maior
            u = self.s * q[:, 0] * fator + self.cu
            v = -self.s * q[:, 1] * fator + self.cv
        else:
            u = self.s * q[:, 0] + self.cu
            v = -self.s * q[:, 1] + self.cv
        return u, v, q[:, 2]

def _dentro(vista, P, folga_px=0.0):
    """Ponto cai dentro da silhueta? (com folga em px para não comer borda por arredondamento)"""
    u, v, _ = vista.projetar(P)
    H, W = vista.mascara.shape
    ui, vi = np.round(u).astype(np.int64), np.round(v).astype(np.int64)
    ok = (ui >= 0) & (vi >= 0) & (ui < W) & (vi < H)
    r = np.zeros(len(P), bool)
    if folga_px > 0:
        if vista.dt_fora is None:
            vista.dt_fora = cv2.distanceTransform((1 - vista.mascara).astype(np.uint8), cv2.DIST_L2, 3)
        r[ok] = vista.dt_fora[vi[ok], ui[ok]] <= folga_px
    else:
        r[ok] = vista.mascara[vi[ok], ui[ok]] > 0
    return r

def _carvar(todas, P, exceto=None):
    occ = np.ones(len(P), bool)
    for w in todas:
        if exceto is not None and (w is exceto or w in _irmas(exceto, todas)):
            continue
        occ &= _dentro(w, P, folga_px=_P["folga_px"])
    return occ

# -*- coding: utf-8 -*-
"""SCAN3D — motor de modelagem 3D por campos de distância (SDF).

Escrito pelo Claude em 17/11/2026 a pedido do doug (infraestrutura; não é aprendizado do Nerael).
Nível básico pedido: o do Paint 3D (formas prontas, inflar desenho, extrudar, juntar, furar, deixar oco, exportar para
impressora 3D). Tudo é um campo de distância numa grade: negativo = dentro, positivo = fora. Juntar = mínimo, cortar = máximo
com o oposto, oco = casca com espessura. A malha sai por cubos marchantes (scikit-image) e é sempre FECHADA (sem buraco),
porque a grade tem uma borda de folga do lado de fora. Isso é o que a impressora 3D precisa.

Unidades: milímetros. Eixos: X = direita, Y = cima, Z = para a frente (para quem olha o robô de frente).
Só numpy/scipy/OpenCV/scikit-image (já no .venv do projeto). Roda só no processador; a placa de vídeo não é necessária.
"""
import base64
import json
import math
import os
import struct

import numpy as np

RES_MAX = 256                 # teto da grade (256^3 float32 = 64 MB por campo); nada de tamanho sem teto
RES_PADRAO = 128


# ===================================================================== grade
class Grade:
    """Caixa de trabalho com voxels cúbicos. `valores` é o campo de distância (mm)."""

    def __init__(self, minimo, maximo, res=RES_PADRAO, folga=0.06):
        mn = np.asarray(minimo, np.float64)
        mx = np.asarray(maximo, np.float64)
        if not (np.all(np.isfinite(mn)) and np.all(np.isfinite(mx))):
            raise ValueError("caixa da grade com número inválido")
        tam = np.maximum(mx - mn, 1e-3)
        f = tam.max() * folga + 1e-6
        mn, mx = mn - f, mx + f
        res = int(max(16, min(RES_MAX, int(res))))
        self.passo = float((mx - mn).max() / (res - 1))
        self.forma = tuple(int(math.ceil((mx[i] - mn[i]) / self.passo)) + 1 for i in range(3))
        self.minimo = mn
        self.valores = np.full(self.forma, 1e3, np.float32)   # tudo fora

    def eixos(self):
        return [self.minimo[i] + self.passo * np.arange(self.forma[i], dtype=np.float32) for i in range(3)]

    def pontos(self):
        """Coordenadas de cada voxel (3 arrays com a forma da grade)."""
        x, y, z = self.eixos()
        return np.meshgrid(x, y, z, indexing="ij")

    def copia_vazia(self):
        g = Grade.__new__(Grade)
        g.passo, g.forma, g.minimo = self.passo, self.forma, self.minimo.copy()
        g.valores = np.full(self.forma, 1e3, np.float32)
        return g


# ===================================================================== formas prontas (campos de distância)
def _rot(eixo_graus):
    """Matriz de rotação a partir de (rx, ry, rz) em graus (ordem X, depois Y, depois Z)."""
    rx, ry, rz = [math.radians(float(a)) for a in (eixo_graus or (0, 0, 0))]
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def _local(P, centro, rot):
    """Leva os pontos da grade para o sistema da forma (centro na origem, sem rotação)."""
    X, Y, Z = P
    c = np.asarray(centro, np.float32)
    X, Y, Z = X - c[0], Y - c[1], Z - c[2]
    if rot is not None and any(abs(float(a)) > 1e-9 for a in rot):
        R = _rot(rot).T.astype(np.float32)      # inversa = transposta
        X, Y, Z = (R[0, 0] * X + R[0, 1] * Y + R[0, 2] * Z, R[1, 0] * X + R[1, 1] * Y + R[1, 2] * Z,
                   R[2, 0] * X + R[2, 1] * Y + R[2, 2] * Z)
    return X, Y, Z


def sdf_esfera(P, centro, raio, rot=None, escala=(1, 1, 1)):
    X, Y, Z = _local(P, centro, rot)
    e = np.asarray(escala, np.float32)
    # elipsoide aproximado (distância correta para esfera; boa para elipsoide pouco achatado)
    k0 = np.sqrt((X / e[0]) ** 2 + (Y / e[1]) ** 2 + (Z / e[2]) ** 2)
    return (k0 - raio) * float(e.min())


def sdf_caixa(P, centro, tamanho, raio_canto=0.0, rot=None):
    X, Y, Z = _local(P, centro, rot)
    m = np.asarray(tamanho, np.float32) / 2.0 - raio_canto
    m = np.maximum(m, 1e-3)
    qx, qy, qz = np.abs(X) - m[0], np.abs(Y) - m[1], np.abs(Z) - m[2]
    fora = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2)
    dentro = np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0)
    return fora + dentro - raio_canto


def sdf_cilindro(P, centro, raio, altura, rot=None, raio_canto=0.0):
    """Cilindro em pé (eixo Y). Para deitar, rot=(90,0,0) (eixo Z) ou (0,0,90) (eixo X)."""
    X, Y, Z = _local(P, centro, rot)
    dr = np.sqrt(X * X + Z * Z) - (raio - raio_canto)
    dy = np.abs(Y) - (altura / 2.0 - raio_canto)
    return np.minimum(np.maximum(dr, dy), 0) + np.sqrt(np.maximum(dr, 0) ** 2 + np.maximum(dy, 0) ** 2) - raio_canto


def sdf_capsula(P, a, b, raio):
    X, Y, Z = P
    a = np.asarray(a, np.float32)
    b = np.asarray(b, np.float32)
    ba = b - a
    d2 = float(ba @ ba) or 1e-9
    px, py, pz = X - a[0], Y - a[1], Z - a[2]
    h = np.clip((px * ba[0] + py * ba[1] + pz * ba[2]) / d2, 0, 1)
    return np.sqrt((px - ba[0] * h) ** 2 + (py - ba[1] * h) ** 2 + (pz - ba[2] * h) ** 2) - raio


def sdf_toro(P, centro, raio_maior, raio_menor, rot=None):
    """Anel deitado no plano XZ (eixo Y). Ex.: arco do fone de ouvido = toro em pé (rot=(90,0,0)) cortado ao meio."""
    X, Y, Z = _local(P, centro, rot)
    q = np.sqrt(X * X + Z * Z) - raio_maior
    return np.sqrt(q * q + Y * Y) - raio_menor


def sdf_cone(P, centro, raio_base, raio_topo, altura, rot=None):
    """Tronco de cone em pé (eixo Y), base embaixo."""
    X, Y, Z = _local(P, centro, rot)
    r = np.sqrt(X * X + Z * Z)
    h = altura / 2.0
    t = np.clip((Y + h) / max(altura, 1e-6), 0, 1)
    rr = raio_base + (raio_topo - raio_base) * t
    inc = math.sqrt(1 + ((raio_base - raio_topo) / max(altura, 1e-6)) ** 2)
    d_lado = (r - rr) / inc
    d_y = np.abs(Y) - h
    return np.minimum(np.maximum(d_lado, d_y), 0) + np.sqrt(np.maximum(d_lado, 0) ** 2 + np.maximum(d_y, 0) ** 2)


# ---------------------------------------------------- 2D -> 3D (o coração do "desenho vira objeto")
def _sdf2d_de_mascara(mask, passo_px):
    """Campo de distância 2D (px -> mm) de uma máscara binária: negativo dentro."""
    import cv2
    m = (np.asarray(mask) > 0).astype(np.uint8)
    if m.sum() == 0:
        return np.full(m.shape, 1e3, np.float32)
    den = cv2.distanceTransform(m, cv2.DIST_L2, 5)
    fora = cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)
    return ((fora - den) * passo_px).astype(np.float32)


def _amostrar2d(campo, u, v):
    """Amostra bilinear de campo[v, u] (px). Fora da imagem = longe (fora)."""
    H, W = campo.shape
    u0 = np.floor(u).astype(np.int64)
    v0 = np.floor(v).astype(np.int64)
    fu, fv = (u - u0).astype(np.float32), (v - v0).astype(np.float32)
    dentro = (u0 >= 0) & (v0 >= 0) & (u0 < W - 1) & (v0 < H - 1)
    u0c, v0c = np.clip(u0, 0, W - 2), np.clip(v0, 0, H - 2)
    a = campo[v0c, u0c] * (1 - fu) + campo[v0c, u0c + 1] * fu
    b = campo[v0c + 1, u0c] * (1 - fu) + campo[v0c + 1, u0c + 1] * fu
    r = a * (1 - fv) + b * fv
    return np.where(dentro, r, 1e3).astype(np.float32)


def sdf_extrudar(P, mask, largura_mm, profundidade_mm, centro=(0, 0, 0), plano="frente", raio_borda=0.0):
    """Extrusão de um desenho (máscara 2D) como placa reta. plano 'frente' = desenho no XY, espessura em Z;
    'topo' = desenho no XZ (visto de cima), espessura em Y; 'lado' = desenho no ZY, espessura em X."""
    H, W = mask.shape
    mm_px = largura_mm / float(W)
    d2 = _sdf2d_de_mascara(mask, mm_px)
    X, Y, Z = P
    c = np.asarray(centro, np.float32)
    if plano == "frente":
        u = (X - c[0]) / mm_px + W / 2.0
        v = -(Y - c[1]) / mm_px + H / 2.0
        w = Z - c[2]
    elif plano == "topo":
        u = (X - c[0]) / mm_px + W / 2.0
        v = (Z - c[2]) / mm_px + H / 2.0      # topo: para baixo na imagem = para a frente
        w = Y - c[1]
    else:
        u = -(Z - c[2]) / mm_px + W / 2.0     # lado direito do robô: frente dele fica à esquerda da imagem
        v = -(Y - c[1]) / mm_px + H / 2.0
        w = X - c[0]
    dxy = _amostrar2d(d2, u, v) + raio_borda
    dz = np.abs(w) - (profundidade_mm / 2.0 - raio_borda)
    return np.minimum(np.maximum(dxy, dz), 0) + np.sqrt(np.maximum(dxy, 0) ** 2 + np.maximum(dz, 0) ** 2) - raio_borda


def sdf_inflar(P, mask, largura_mm, profundidade_mm, centro=(0, 0, 0), perfil=0.5, achatar=0.0):
    """INFLAR (o "3D doodle" do Paint 3D): o desenho vira um volume redondo, mais grosso no meio e fino nas bordas.
    perfil 0.5 = almofada (raiz), 1.0 = cunha (linear), 0.25 = quase reto (pão de forma). achatar 0..1 deixa a frente
    mais plana (ex.: tela do robô)."""
    import cv2
    H, W = mask.shape
    mm_px = largura_mm / float(W)
    m = (np.asarray(mask) > 0).astype(np.uint8)
    den = cv2.distanceTransform(m, cv2.DIST_L2, 5)
    dmax = float(den.max()) or 1.0
    esp = (np.clip(den / dmax, 0, 1) ** float(perfil)) * (profundidade_mm / 2.0)
    if achatar > 0:
        esp = np.minimum(esp, (1 - 0.5 * achatar) * profundidade_mm / 2.0) / max(1e-6, (1 - 0.5 * achatar))
        esp = np.minimum(esp, profundidade_mm / 2.0)
    d2 = _sdf2d_de_mascara(m, mm_px)
    X, Y, Z = P
    c = np.asarray(centro, np.float32)
    u = (X - c[0]) / mm_px + W / 2.0
    v = -(Y - c[1]) / mm_px + H / 2.0
    meia = _amostrar2d(esp.astype(np.float32), u, v)
    meia = np.where(meia >= 1e3, 0, meia)
    dz = np.abs(Z - c[2]) - meia
    dxy = _amostrar2d(d2, u, v)
    return np.maximum(dxy, dz)


def sdf_tornear(P, perfil_rz, centro=(0, 0, 0), rot=None):
    """TORNO: gira um perfil (lista de (raio, altura) de baixo para cima, mm) em volta do eixo Y.
    Bom para rodas, cúpulas, olhos, botões, o arco do fone."""
    X, Y, Z = _local(P, centro, rot)
    pr = np.asarray(perfil_rz, np.float64)
    if pr.ndim != 2 or len(pr) < 2:
        raise ValueError("perfil do torno precisa de 2 ou mais pontos (raio, altura)")
    r = np.sqrt(X * X + Z * Z)
    ys = pr[:, 1]
    ordem = np.argsort(ys)
    ys, rs = ys[ordem], pr[ordem, 0]
    rr = np.interp(Y, ys, rs, left=-1, right=-1).astype(np.float32)
    d_lado = r - rr
    d_y = np.maximum(ys[0] - Y, Y - ys[-1])
    return np.where(rr < 0, np.maximum(d_y, r * 0 + 1e-3), np.maximum(d_lado, d_y)).astype(np.float32)


# ===================================================================== combinar (operações booleanas)
def juntar(a, b, suave=0.0):
    if suave <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / suave, 0, 1)
    return b * (1 - h) + a * h - suave * h * (1 - h)


def cortar(a, b):
    """a menos b (furo, recorte)."""
    return np.maximum(a, -b)


def intersecao(a, b):
    return np.maximum(a, b)


def casca(a, espessura):
    """Deixa OCO com parede de `espessura` mm (por dentro da forma)."""
    return np.maximum(a, -(a + espessura))


def espelhar_x(valores):
    """Força simetria esquerda/direita (plano X = centro da grade): fica só o que existe nos dois lados."""
    return np.maximum(valores, valores[::-1, :, :])


# ===================================================================== malha
class Malha:
    def __init__(self, vertices, faces, cores=None, rotulos=None, nome="objeto"):
        self.v = np.asarray(vertices, np.float32).reshape(-1, 3)
        self.f = np.asarray(faces, np.int64).reshape(-1, 3)
        self.cores = None if cores is None else np.clip(np.asarray(cores), 0, 255).astype(np.uint8).reshape(-1, 3)
        self.rotulos = None if rotulos is None else np.asarray(rotulos, np.int32).reshape(-1)
        self.nome = nome

    # ---------------- medidas
    def normais_faces(self):
        a, b, c = self.v[self.f[:, 0]], self.v[self.f[:, 1]], self.v[self.f[:, 2]]
        n = np.cross(b - a, c - a)
        return n, np.linalg.norm(n, axis=1)

    def normais_vertices(self):
        n, _ = self.normais_faces()
        nv = np.zeros_like(self.v)
        for k in range(3):
            np.add.at(nv, self.f[:, k], n)
        return nv / np.maximum(np.linalg.norm(nv, axis=1, keepdims=True), 1e-12)

    def area(self):
        return float(self.normais_faces()[1].sum() / 2.0)

    def volume(self):
        a, b, c = self.v[self.f[:, 0]].astype(np.float64), self.v[self.f[:, 1]].astype(np.float64), self.v[self.f[:, 2]].astype(np.float64)
        return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)

    def caixa(self):
        if len(self.v) == 0:
            return [0, 0, 0], [0, 0, 0]
        return self.v.min(0).tolist(), self.v.max(0).tolist()

    def fechada(self):
        """Cada aresta usada por exatamente 2 triângulos = malha fechada (pronta para impressora)."""
        if len(self.f) == 0:
            return False
        e = np.sort(np.concatenate([self.f[:, [0, 1]], self.f[:, [1, 2]], self.f[:, [2, 0]]]), axis=1)
        _, cont = np.unique(e, axis=0, return_counts=True)
        return bool(np.all(cont == 2))

    def resumo(self):
        mn, mx = self.caixa()
        return dict(vertices=int(len(self.v)), triangulos=int(len(self.f)), area_mm2=round(self.area(), 1),
                    volume_mm3=round(self.volume(), 1), tamanho_mm=[round(mx[i] - mn[i], 2) for i in range(3)],
                    fechada=self.fechada())

    # ---------------- suavizar (Taubin: suaviza sem encolher)
    def suavizar(self, voltas=6, lam=0.5, mu=-0.53):
        if len(self.f) == 0 or voltas <= 0:
            return self
        n = len(self.v)
        e = np.concatenate([self.f[:, [0, 1]], self.f[:, [1, 2]], self.f[:, [2, 0]]])
        e = np.concatenate([e, e[:, ::-1]])
        grau = np.bincount(e[:, 0], minlength=n).astype(np.float32)
        grau[grau == 0] = 1
        v = self.v.astype(np.float32)
        for _ in range(int(voltas)):
            for fator in (lam, mu):
                soma = np.zeros_like(v)
                np.add.at(soma, e[:, 0], v[e[:, 1]])
                v = v + fator * (soma / grau[:, None] - v)
        self.v = v
        return self

    # ---------------- exportar
    def salvar_stl(self, caminho):
        n, ln = self.normais_faces()
        n = n / np.maximum(ln[:, None], 1e-12)
        tri = self.v[self.f]
        dados = np.zeros(len(self.f), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
        dados["n"], dados["v"] = n, tri
        with open(caminho, "wb") as fh:
            fh.write(("SCAN3D " + self.nome)[:80].ljust(80).encode("ascii", "replace"))
            fh.write(struct.pack("<I", len(self.f)))
            fh.write(dados.tobytes())
        return caminho

    def salvar_obj(self, caminho, nomes_rotulos=None):
        """OBJ com cor por vértice (Blender, MeshLab e three.js leem) e um grupo por camada/peça (rótulo)."""
        with open(caminho, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("# SCAN3D (Claude, infraestrutura) - mm, Y para cima\n")
            fh.write("o %s\n" % _nome_seguro(self.nome))
            if self.cores is not None:
                c = self.cores / 255.0
                fh.write("".join("v %.4f %.4f %.4f %.4f %.4f %.4f\n" % (p[0], p[1], p[2], q[0], q[1], q[2]) for p, q in zip(self.v, c)))
            else:
                fh.write("".join("v %.4f %.4f %.4f\n" % tuple(p) for p in self.v))
            if self.rotulos is not None and len(self.rotulos) == len(self.f):
                for r in np.unique(self.rotulos):
                    nome = (nomes_rotulos or {}).get(int(r), "camada_%d" % int(r))
                    fh.write("g %s\n" % _nome_seguro(nome))
                    fh.write("".join("f %d %d %d\n" % tuple(t + 1) for t in self.f[self.rotulos == r]))
            else:
                fh.write("".join("f %d %d %d\n" % tuple(t + 1) for t in self.f))
        return caminho

    def salvar_ply(self, caminho):
        n = len(self.v)
        cab = ["ply", "format binary_little_endian 1.0", "comment SCAN3D", "element vertex %d" % n,
               "property float x", "property float y", "property float z"]
        if self.cores is not None:
            cab += ["property uchar red", "property uchar green", "property uchar blue"]
        cab += ["element face %d" % len(self.f), "property list uchar int vertex_indices", "end_header"]
        with open(caminho, "wb") as fh:
            fh.write(("\n".join(cab) + "\n").encode("ascii"))
            if self.cores is not None:
                d = np.zeros(n, dtype=[("p", "<f4", 3), ("c", "u1", 3)])
                d["p"], d["c"] = self.v, self.cores
            else:
                d = self.v.astype("<f4")
            fh.write(d.tobytes())
            fd = np.zeros(len(self.f), dtype=[("k", "u1"), ("i", "<i4", 3)])
            fd["k"], fd["i"] = 3, self.f
            fh.write(fd.tobytes())
        return caminho

    def salvar_dxf(self, caminho, camada="SCAN3D"):
        """DXF R12 (lê em qualquer CAD: AutoCAD, LibreCAD, FreeCAD, Blender): cada triângulo vira um 3DFACE."""
        L = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "9", "$INSUNITS", "70", "4", "0", "ENDSEC",
             "0", "SECTION", "2", "ENTITIES"]
        lay = _nome_seguro(camada)[:31]
        for t in self.f:
            a, b, c = self.v[t[0]], self.v[t[1]], self.v[t[2]]
            L += ["0", "3DFACE", "8", lay]
            for k, p in enumerate((a, b, c, c)):
                L += ["1%d" % k, "%.4f" % p[0], "2%d" % k, "%.4f" % p[1], "3%d" % k, "%.4f" % p[2]]
        L += ["0", "ENDSEC", "0", "EOF"]
        with open(caminho, "w", encoding="ascii", newline="\r\n") as fh:
            fh.write("\n".join(L) + "\n")
        return caminho

    def para_visor(self):
        """Pacote compacto para o visor 3D (three.js) da galeria e da ROBOFICINA."""
        d = dict(nome=self.nome, n_vertices=int(len(self.v)), n_triangulos=int(len(self.f)),
                 posicoes=base64.b64encode(self.v.astype("<f4").tobytes()).decode(),
                 indices=base64.b64encode(self.f.astype("<u4").tobytes()).decode())
        if self.cores is not None:
            d["cores"] = base64.b64encode(self.cores.astype("u1").tobytes()).decode()
        if self.rotulos is not None:
            d["rotulos"] = base64.b64encode(self.rotulos.astype("<u2").tobytes()).decode()
        return d


def _nome_seguro(s):
    import re
    s = re.sub(r"[^A-Za-z0-9_\-]", "_", str(s or "objeto"))
    return s or "objeto"


def malha_de_grade(grade, nivel=0.0, suavizar=4, nome="objeto"):
    """Cubos marchantes (scikit-image). A borda de folga garante malha fechada."""
    from skimage.measure import marching_cubes
    vals = grade.valores
    if not np.isfinite(vals).all():
        vals = np.nan_to_num(vals, nan=1e3, posinf=1e3, neginf=-1e3)
    if vals.min() >= nivel or vals.max() <= nivel:
        return Malha(np.zeros((0, 3)), np.zeros((0, 3)), nome=nome)
    pad = np.pad(vals, 1, constant_values=1e3)        # garante fechamento mesmo se a forma encostar na borda
    v, f, _, _ = marching_cubes(pad, level=nivel, spacing=(grade.passo,) * 3, allow_degenerate=False)
    v = v - grade.passo + grade.minimo.astype(np.float32)
    f = f[:, ::-1].copy()                              # normais para fora (convenção do scikit é o contrário aqui)
    m = Malha(v, f, nome=nome)
    if m.volume() < 0:
        m.f = m.f[:, ::-1].copy()
    if suavizar:
        m.suavizar(suavizar)
    return m


def ler_stl(caminho):
    with open(caminho, "rb") as fh:
        dados = fh.read()
    if len(dados) < 84:
        raise ValueError("STL vazio ou cortado")
    if dados[:5].lower() == b"solid" and b"facet" in dados[:1000]:
        vs = []
        for ln in dados.decode("ascii", "replace").splitlines():
            p = ln.split()
            if len(p) == 4 and p[0] == "vertex":
                vs.append([float(x) for x in p[1:]])
        v = np.asarray(vs, np.float32)
    else:
        n = struct.unpack("<I", dados[80:84])[0]
        if 84 + 50 * n > len(dados) or n > 20_000_000:
            raise ValueError("STL binário com tamanho errado")
        d = np.frombuffer(dados, dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")], count=n, offset=84)
        v = d["v"].reshape(-1, 3)
    if len(v) % 3 or not np.isfinite(v).all():
        raise ValueError("STL com vértices inválidos")
    u, inv = np.unique(np.round(v, 5), axis=0, return_inverse=True)
    return Malha(u, inv.reshape(-1, 3), nome=os.path.splitext(os.path.basename(caminho))[0])


# ===================================================================== DXF 2D (perfis de CAD -> extrusão)
def ler_dxf_2d(caminho, passos_arco=48):
    """Lê LINE, LWPOLYLINE, POLYLINE/VERTEX, CIRCLE e ARC de um DXF (ASCII). Devolve lista de polígonos [(x, y), ...] em mm.
    Linhas soltas encadeadas por ponta viram polígono quando fecham."""
    with open(caminho, "r", encoding="utf-8", errors="replace") as fh:
        txt = fh.read().splitlines()
    if len(txt) > 4_000_000:
        raise ValueError("DXF grande demais")
    pares = []
    for i in range(0, len(txt) - 1, 2):
        try:
            pares.append((int(txt[i].strip()), txt[i + 1].strip()))
        except ValueError:
            continue
    polis, linhas = [], []
    i = 0
    while i < len(pares):
        c, val = pares[i]
        if c != 0:
            i += 1
            continue
        tipo = val.upper()
        j = i + 1
        grupo = []
        while j < len(pares) and pares[j][0] != 0:
            grupo.append(pares[j])
            j += 1

        def num(cod, padrao=0.0):
            for k, v in grupo:
                if k == cod:
                    try:
                        return float(v)
                    except ValueError:
                        return padrao
            return padrao
        if tipo == "LINE":
            linhas.append(((num(10), num(20)), (num(11), num(21))))
        elif tipo == "LWPOLYLINE":
            xs = [float(v) for k, v in grupo if k == 10]
            ys = [float(v) for k, v in grupo if k == 20]
            if len(xs) >= 2:
                polis.append(list(zip(xs, ys)))
        elif tipo == "CIRCLE":
            cx, cy, r = num(10), num(20), abs(num(40))
            if r > 0:
                polis.append([(cx + r * math.cos(t), cy + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, passos_arco, endpoint=False)])
        elif tipo == "ARC":
            cx, cy, r, a0, a1 = num(10), num(20), abs(num(40)), num(50), num(51)
            if a1 < a0:
                a1 += 360
            ts = np.radians(np.linspace(a0, a1, max(4, int(passos_arco * (a1 - a0) / 360))))
            pts = [(cx + r * math.cos(t), cy + r * math.sin(t)) for t in ts]
            for k in range(len(pts) - 1):
                linhas.append((pts[k], pts[k + 1]))
        elif tipo == "POLYLINE":
            pts = []
            k = j
            while k < len(pares):
                if pares[k] == (0, "VERTEX"):
                    g = []
                    k += 1
                    while k < len(pares) and pares[k][0] != 0:
                        g.append(pares[k])
                        k += 1
                    d = dict(g)
                    try:
                        pts.append((float(d.get(10, 0)), float(d.get(20, 0))))
                    except ValueError:
                        pass
                elif pares[k] == (0, "SEQEND"):
                    break
                else:
                    k += 1
            if len(pts) >= 2:
                polis.append(pts)
            j = k + 1
        i = j
    # encadear linhas soltas
    restantes = [list(l) for l in linhas]
    while restantes:
        cad = restantes.pop(0)
        mudou = True
        while mudou:
            mudou = False
            for k, (a, b) in enumerate(restantes):
                if _perto(a, cad[-1]):
                    cad.append(b)
                elif _perto(b, cad[-1]):
                    cad.append(a)
                else:
                    continue
                restantes.pop(k)
                mudou = True
                break
        if len(cad) >= 3:
            polis.append(cad)
    return polis


def _perto(a, b, tol=1e-3):
    return abs(a[0] - b[0]) < tol and abs(a[1] - b[1]) < tol


def salvar_dxf_2d(caminho, poligonos, camada="CONTORNO", fechados=True):
    """Contornos 2D em DXF R12 (POLYLINE) — para levar o contorno de uma foto para o CAD/cortadora."""
    L = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"]
    for pol in poligonos:
        if len(pol) < 2:
            continue
        L += ["0", "POLYLINE", "8", _nome_seguro(camada)[:31], "66", "1", "70", "1" if fechados else "0"]
        for x, y in pol:
            L += ["0", "VERTEX", "8", _nome_seguro(camada)[:31], "10", "%.4f" % x, "20", "%.4f" % y, "30", "0.0"]
        L += ["0", "SEQEND"]
    L += ["0", "ENDSEC", "0", "EOF"]
    with open(caminho, "w", encoding="ascii", newline="\r\n") as fh:
        fh.write("\n".join(L) + "\n")
    return caminho


def mascara_de_poligonos(poligonos, px_por_mm=4.0, borda_mm=2.0, max_lado=2048):
    """Polígonos em mm -> máscara (para extrudar). Furos: polígono dentro de outro inverte (regra par/ímpar)."""
    import cv2
    pts = np.concatenate([np.asarray(p, np.float64) for p in poligonos if len(p) >= 3])
    mn, mx = pts.min(0) - borda_mm, pts.max(0) + borda_mm
    esc = min(px_por_mm, max_lado / max(1e-6, (mx - mn).max()))
    W, H = int(math.ceil((mx[0] - mn[0]) * esc)) + 1, int(math.ceil((mx[1] - mn[1]) * esc)) + 1
    m = np.zeros((H, W), np.uint8)
    for p in poligonos:
        if len(p) < 3:
            continue
        q = np.asarray(p, np.float64)
        q = np.stack([(q[:, 0] - mn[0]) * esc, (mx[1] - q[:, 1]) * esc], 1).round().astype(np.int32)
        cam = np.zeros_like(m)
        cv2.fillPoly(cam, [q], 1)
        m ^= cam
    largura_mm = W / esc
    return m, largura_mm, ((mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2)


# ===================================================================== modelo descrito em JSON (receita)
def construir(receita, res=RES_PADRAO, suavizar=3):
    """Constrói um objeto a partir de uma receita JSON (lista de passos), como no Paint 3D:
    {"nome": "...", "passos": [{"forma": "caixa", "centro": [..], "tamanho": [..], "raio_canto": 4, "op": "juntar"},
                               {"forma": "cilindro", ..., "op": "cortar"}, ..., {"oco": 2.0}, {"espelhar": "x"}]}
    Formas: esfera, caixa, cilindro, capsula, toro, cone, torno, extrudar(mascara/png), inflar(mascara/png).
    Operações: juntar (padrão), cortar, intersecao, juntar_suave (com "suave": mm)."""
    passos = list(receita.get("passos") or [])
    if not passos:
        raise ValueError("receita sem passos")
    if len(passos) > 500:
        raise ValueError("receita com passos demais (máx. 500)")
    mn, mx = _caixa_receita(passos)
    g = Grade(mn, mx, res=res)
    P = g.pontos()
    campo = None
    for p in passos:
        if "oco" in p:
            if campo is not None:
                campo = casca(campo, float(p["oco"]))
            continue
        if p.get("espelhar") == "x":
            if campo is not None:
                campo = espelhar_x(campo)
            continue
        d = _forma(P, p)
        op = p.get("op", "juntar")
        if campo is None:
            campo = d if op in ("juntar", "juntar_suave") else None
            continue
        if op == "cortar":
            campo = cortar(campo, d)
        elif op == "intersecao":
            campo = intersecao(campo, d)
        elif op == "juntar_suave":
            campo = juntar(campo, d, float(p.get("suave", 2.0)))
        else:
            campo = juntar(campo, d)
    if campo is None:
        raise ValueError("nenhuma forma para juntar")
    g.valores = campo.astype(np.float32)
    return malha_de_grade(g, suavizar=suavizar, nome=receita.get("nome", "objeto")), g


def _forma(P, p):
    f = p.get("forma")
    rot = p.get("rot")
    c = p.get("centro", (0, 0, 0))
    if f == "esfera":
        return sdf_esfera(P, c, float(p["raio"]), rot, p.get("escala", (1, 1, 1)))
    if f == "caixa":
        return sdf_caixa(P, c, p["tamanho"], float(p.get("raio_canto", 0)), rot)
    if f == "cilindro":
        return sdf_cilindro(P, c, float(p["raio"]), float(p["altura"]), rot, float(p.get("raio_canto", 0)))
    if f == "capsula":
        return sdf_capsula(P, p["a"], p["b"], float(p["raio"]))
    if f == "toro":
        return sdf_toro(P, c, float(p["raio_maior"]), float(p["raio_menor"]), rot)
    if f == "cone":
        return sdf_cone(P, c, float(p["raio_base"]), float(p["raio_topo"]), float(p["altura"]), rot)
    if f == "torno":
        return sdf_tornear(P, p["perfil"], c, rot)
    if f in ("extrudar", "inflar"):
        m = _mascara_de(p)
        if f == "extrudar":
            return sdf_extrudar(P, m, float(p["largura"]), float(p["profundidade"]), c, p.get("plano", "frente"), float(p.get("raio_borda", 0)))
        return sdf_inflar(P, m, float(p["largura"]), float(p["profundidade"]), c, float(p.get("perfil", 0.5)), float(p.get("achatar", 0)))
    raise ValueError("forma desconhecida: %r" % f)


def _mascara_de(p):
    import cv2
    if isinstance(p.get("mascara"), np.ndarray):
        return p["mascara"]
    if p.get("png"):
        im = cv2.imdecode(np.fromfile(p["png"], np.uint8), cv2.IMREAD_UNCHANGED)
        if im is None:
            raise ValueError("não consegui ler a imagem da máscara")
        if im.ndim == 3 and im.shape[2] == 4:
            return (im[..., 3] > 127).astype(np.uint8)
        g = im if im.ndim == 2 else cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        return (g < 128).astype(np.uint8)
    if p.get("dxf"):
        m, _, _ = mascara_de_poligonos(ler_dxf_2d(p["dxf"]))
        return m
    raise ValueError("extrudar/inflar precisa de 'mascara', 'png' ou 'dxf'")


def _caixa_receita(passos):
    """Caixa que contém todas as formas (com folga)."""
    mn = np.array([np.inf] * 3)
    mx = -mn
    for p in passos:
        f = p.get("forma")
        if not f:
            continue
        c = np.asarray(p.get("centro", (0, 0, 0)), np.float64)
        if f == "esfera":
            r = float(p["raio"]) * max(p.get("escala", (1, 1, 1)))
            e = np.array([r, r, r])
        elif f == "caixa":
            e = np.asarray(p["tamanho"], np.float64) / 2
            if p.get("rot"):
                e = np.full(3, np.linalg.norm(e))
        elif f == "cilindro":
            e = np.array([float(p["raio"]), float(p["altura"]) / 2, float(p["raio"])])
            if p.get("rot"):
                e = np.full(3, max(float(p["raio"]), float(p["altura"]) / 2) * 1.42)
        elif f == "capsula":
            a, b, r = np.asarray(p["a"], float), np.asarray(p["b"], float), float(p["raio"])
            mn = np.minimum(mn, np.minimum(a, b) - r)
            mx = np.maximum(mx, np.maximum(a, b) + r)
            continue
        elif f == "toro":
            r = float(p["raio_maior"]) + float(p["raio_menor"])
            e = np.array([r, r, r])
        elif f == "cone":
            r = max(float(p["raio_base"]), float(p["raio_topo"]))
            e = np.full(3, max(r, float(p["altura"]) / 2) * (1.42 if p.get("rot") else 1))
        elif f == "torno":
            pr = np.asarray(p["perfil"], float)
            r = float(np.abs(pr[:, 0]).max())
            e = np.array([r, max(abs(pr[:, 1]).max(), 1), r]) * (1.42 if p.get("rot") else 1)
            e[1] = max(e[1], r if p.get("rot") else e[1])
        elif f in ("extrudar", "inflar"):
            m = _mascara_de(p)
            larg = float(p["largura"])
            alt = larg * m.shape[0] / m.shape[1]
            prof = float(p["profundidade"])
            plano = p.get("plano", "frente")
            e = np.array([larg / 2, alt / 2, prof / 2]) if plano == "frente" or f == "inflar" else (
                np.array([larg / 2, prof / 2, alt / 2]) if plano == "topo" else np.array([prof / 2, alt / 2, larg / 2]))
        else:
            continue
        mn = np.minimum(mn, c - e)
        mx = np.maximum(mx, c + e)
    if not np.all(np.isfinite(mn)):
        raise ValueError("receita sem forma com tamanho")
    return mn, mx


def exportar_tudo(malha, pasta, base, formatos=("stl", "obj", "ply", "dxf", "json"), nomes_rotulos=None):
    os.makedirs(pasta, exist_ok=True)
    out = {}
    if len(malha.f) == 0:
        raise ValueError("malha vazia: nada para exportar")
    if "stl" in formatos:
        out["stl"] = malha.salvar_stl(os.path.join(pasta, base + ".stl"))
    if "obj" in formatos:
        out["obj"] = malha.salvar_obj(os.path.join(pasta, base + ".obj"), nomes_rotulos)
    if "ply" in formatos:
        out["ply"] = malha.salvar_ply(os.path.join(pasta, base + ".ply"))
    if "dxf" in formatos:
        out["dxf"] = malha.salvar_dxf(os.path.join(pasta, base + ".dxf"))
    if "json" in formatos:
        caminho = os.path.join(pasta, base + ".visor.json")
        d = malha.para_visor()
        d["resumo"] = malha.resumo()
        if nomes_rotulos:
            d["nomes_rotulos"] = {str(k): v for k, v in nomes_rotulos.items()}
        with open(caminho, "w", encoding="utf-8") as fh:
            json.dump(d, fh)
        out["json"] = caminho
    return out

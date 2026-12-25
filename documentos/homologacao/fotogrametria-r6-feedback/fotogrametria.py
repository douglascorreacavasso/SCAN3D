# -*- coding: utf-8 -*-
"""SCAN3D — FOTOGRAMETRIA: várias fotos e vídeos JUNTOS -> objeto 3D na escala certa, pronto para imprimir.

Escrito pelo Claude em 02/12/2026 (infraestrutura; nada disto é aprendizado do Nerael). Pedido do doug de 01/12: "mando um
vídeo ou fotos ou as duas coisas e ele converte para um objeto tridimensional; cada foto ou vídeo a mais aumenta a resolução;
posso dar as medidas (altura...) se eu medir, ou mais ou menos quanto eu acho; e sai o objeto para a impressora 3D".

Diferença para o caminho antigo (reconstrucao.py): lá o ângulo de cada foto tinha de ser dito (ou o vídeo tinha de ser um
prato girando). Aqui o programa ACHA SOZINHO onde estava a câmera em cada foto, como os programas de fotogrametria abertos
(COLMAP, Meshroom/AliceVision, OpenMVG) fazem, com as mesmas ideias clássicas, escritas do zero com o OpenCV e o SciPy
que já estão no PC (sem modelo baixado, sem código copiado):
  1. PONTOS: pontos marcantes (SIFT) só em cima do objeto (a máscara do recorte tira o fundo: serve para câmera andando em
     volta do objeto parado E para objeto girando na frente de câmera parada);
  2. CASAR: os mesmos pontos em pares de fotos, conferidos pela geometria de duas vistas (matriz fundamental);
  3. CÂMERAS: começa pelo melhor par (matriz essencial), depois encaixa uma foto de cada vez (PnP) e triangula pontos novos;
     no fim um AJUSTE DE FEIXES (bundle adjustment) acerta todas as câmeras, a distância focal e os pontos juntos;
  4. FORMA: escultura pelas silhuetas com as câmeras de verdade (perspectiva, qualquer ângulo, inclinação e giro). Cada
     vista nova corta mais pedra; por isso cada foto a mais deixa a forma mais justa e a grade mais fina;
  5. ESCALA: a medida que o doug der (altura, largura ou profundidade, medida ou chutada); sem medida, 100 mm de altura e aviso;
  6. MALHA FECHADA (cubos marchantes num campo de distância), com cor das fotos e a evidência de cada ponto
     (observado / desconhecido), STL/OBJ/PLY/3MF prontos para o Modelar e o Preparar e imprimir.
Limite honesto: a escultura por silhuetas não vê buraco que não aparece no contorno (concha, boca, vão escondido). Para isso
é preciso a nuvem DENSA (estéreo de muitas vistas), que é o que o COLMAP faz com a placa de vídeo; o SCAN3D chama o COLMAP
se ele estiver em E:\\PROJETOS\\SCAN3D\\MOTORES\\colmap (ver usar_colmap).
"""
import json
import math
import os
import time

import cv2
import numpy as np
from scipy import ndimage
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix

from . import contorno as C
from . import modelagem as M

LADO_MAX = 1280          # fotos maiores são reduzidas (o detalhe extra não ajuda o casamento e custa memória)
FOTOS_MAX = 80
QUADROS_POR_VIDEO = 24
MIN_INLIERS_PAR = 25
ERRO_REPROJ_PX = 4.0


# ===================================================================== entradas
class Foto:
    def __init__(self, img, mascara, nome, grupo, confianca=1.0):
        h, w = img.shape[:2]
        k = min(1.0, LADO_MAX / float(max(h, w)))
        if k < 1.0:
            img = cv2.resize(img, (int(round(w * k)), int(round(h * k))), interpolation=cv2.INTER_AREA)
            mascara = cv2.resize(mascara.astype(np.uint8), (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST)
        self.img = img
        self.mascara = (np.asarray(mascara) > 0).astype(np.uint8)
        self.nome, self.grupo, self.confianca = nome, grupo, float(confianca)
        self.H, self.W = img.shape[:2]
        self.kp = self.desc = None
        self.R = self.t = None            # câmera achada (mundo -> câmera, padrão do OpenCV)
        self.dt_fora = None

    @property
    def registrada(self):
        return self.R is not None

    def centro(self):
        return -self.R.T @ self.t


def nitidez(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    return float(cv2.Laplacian(g, cv2.CV_64F).var())


def ler_img(caminho):
    img = cv2.imdecode(np.fromfile(caminho, np.uint8), cv2.IMREAD_COLOR)   # imread não abre caminho com acento
    if img is None:
        raise ValueError("não consegui abrir a imagem: %s" % os.path.basename(caminho))
    return img


def quadros_do_video(caminho, n=QUADROS_POR_VIDEO, ini_s=None, fim_s=None):
    """n quadros espalhados no vídeo (ou no trecho ini_s..fim_s); de cada vizinhança fica o mais nítido."""
    cap = cv2.VideoCapture(caminho)
    if not cap.isOpened():
        raise ValueError("não consegui abrir o vídeo: %s" % os.path.basename(caminho))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    a = int((ini_s or 0) * fps)
    b = min(total - 1, int(fim_s * fps)) if fim_s else total - 1
    if total <= 0 or b <= a:
        cap.release()
        raise ValueError("vídeo sem quadros no trecho pedido: %s" % os.path.basename(caminho))
    alvos = np.linspace(a, b, max(2, n)).round().astype(int)
    viz = max(1, int((b - a) / max(2, n) / 4))         # olha alguns quadros em volta e fica com o mais nítido
    out = []
    for q in alvos:
        melhor = None
        for d in range(0, viz + 1, max(1, viz // 3)):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(min(b, q + d)))
            ok, img = cap.read()
            if ok:
                s = nitidez(img)
                if melhor is None or s > melhor[0]:
                    melhor = (s, img, int(min(b, q + d)))
        if melhor:
            out.append((melhor[2], melhor[2] / fps, melhor[1]))
    cap.release()
    return out


def preparar_entradas(fotos=(), videos=(), quadros_por_video=QUADROS_POR_VIDEO, ao_progredir=None):
    """fotos: [{"imagem": array BGR ou "caminho", "caixa", "ponto", "nome"}]; videos: [{"caminho", "caixa", "ini_s", "fim_s"}].
    Recorta o objeto em cada imagem (CIS/GrabCut do contorno.py) e devolve [Foto]."""
    log = ao_progredir or (lambda s: None)
    lista = []
    for k, f in enumerate(fotos):
        img = f["imagem"] if isinstance(f.get("imagem"), np.ndarray) else ler_img(f["caminho"])
        seg = C.segmentar(img, caixa=f.get("caixa"), ponto=f.get("ponto"))
        if seg["mascara"].sum() < 50:
            log("foto %s: não achei o objeto (sem recorte); ficou de fora" % (f.get("nome") or k + 1))
            continue
        lista.append(Foto(img, seg["mascara"], f.get("nome") or "foto%02d" % (k + 1), "fotos", seg["confianca"]))
    for j, v in enumerate(videos):
        qs = quadros_do_video(v["caminho"], int(v.get("quadros") or quadros_por_video), v.get("ini_s"), v.get("fim_s"))
        caixa = v.get("caixa")
        n0 = len(lista)
        for q, t, img in qs:
            seg = C.segmentar(img, caixa=caixa, ponto=v.get("ponto"))
            if seg["mascara"].sum() < 50 or seg["confianca"] < 0.05:
                continue
            lista.append(Foto(img, seg["mascara"], "video%d_q%05d" % (j + 1, q), "video%d" % (j + 1), seg["confianca"]))
        log("vídeo %d: %d quadros aproveitados de %d" % (j + 1, len(lista) - n0, len(qs)))
    if len(lista) > FOTOS_MAX:
        idx = np.linspace(0, len(lista) - 1, FOTOS_MAX).round().astype(int)
        lista = [lista[i] for i in idx]
    return lista


# ===================================================================== pontos e casamentos
def caracteristicas(fotos, n_pontos=8000):
    sift = cv2.SIFT_create(nfeatures=n_pontos, contrastThreshold=0.02)
    clahe = cv2.createCLAHE(2.0, (8, 8))
    for f in fotos:
        g = clahe.apply(cv2.cvtColor(f.img, cv2.COLOR_BGR2GRAY))
        r = max(3, int(0.02 * max(f.W, f.H)))
        mk = cv2.dilate(f.mascara * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
        kp, d = sift.detectAndCompute(g, mk)
        if d is None or len(kp) < 8:
            f.kp, f.desc = np.zeros((0, 2), np.float32), np.zeros((0, 128), np.float32)
            continue
        d = d / (np.abs(d).sum(1, keepdims=True) + 1e-7)       # RootSIFT (casa melhor que o SIFT puro)
        f.desc = np.sqrt(d).astype(np.float32)
        f.kp = np.array([p.pt for p in kp], np.float32)


def _casar_par(fa, fb, razao=0.8):
    if len(fa.kp) < 8 or len(fb.kp) < 8:
        return None
    fl = cv2.FlannBasedMatcher(dict(algorithm=1, trees=4), dict(checks=64))
    m1 = fl.knnMatch(fa.desc, fb.desc, k=2)
    m2 = fl.knnMatch(fb.desc, fa.desc, k=2)
    ida = {m[0].queryIdx: m[0].trainIdx for m in m1 if len(m) == 2 and m[0].distance < razao * m[1].distance}
    volta = {m[0].queryIdx: m[0].trainIdx for m in m2 if len(m) == 2 and m[0].distance < razao * m[1].distance}
    pares = np.array([(a, b) for a, b in ida.items() if volta.get(b) == a], np.int64)   # casamento nos dois sentidos
    if len(pares) < MIN_INLIERS_PAR:
        return None
    pa, pb = fa.kp[pares[:, 0]], fb.kp[pares[:, 1]]
    F, ok = cv2.findFundamentalMat(pa, pb, cv2.USAC_MAGSAC, 1.5, 0.999, 5000)
    if F is None or ok is None:
        return None
    ok = ok.ravel().astype(bool)
    if ok.sum() < MIN_INLIERS_PAR:
        return None
    Hm, okh = cv2.findHomography(pa[ok], pb[ok], cv2.RANSAC, 4.0)
    razao_h = float(okh.sum()) / ok.sum() if okh is not None else 1.0
    return dict(pares=pares[ok], razao_h=razao_h)


def casar_todos(fotos, ao_progredir=None):
    log = ao_progredir or (lambda s: None)
    n = len(fotos)
    cand = []
    for i in range(n):
        for j in range(i + 1, n):
            mesmo_video = fotos[i].grupo == fotos[j].grupo and fotos[i].grupo.startswith("video")
            # quadros do mesmo vídeo: só os vizinhos próximos e alguns de longe (fecha a volta) — evita n² casamentos
            if mesmo_video and n > 30 and (j - i) > 4 and (j - i) % 5:
                continue
            cand.append((i, j))
    casamentos = {}
    t0 = time.time()
    for k, (i, j) in enumerate(cand):
        r = _casar_par(fotos[i], fotos[j])
        if r:
            casamentos[(i, j)] = r
        if k % 50 == 49:
            log("casando pontos: %d de %d pares (%.0f s)" % (k + 1, len(cand), time.time() - t0))
    return casamentos


def trilhas(fotos, casamentos):
    """Junta os casamentos em TRILHAS (o mesmo ponto do objeto visto em várias fotos). União-busca."""
    base = np.cumsum([0] + [len(f.kp) for f in fotos])
    pai = {}

    def achar(x):
        while pai.get(x, x) != x:
            pai[x] = pai.get(pai[x], pai[x])
            x = pai[x]
        return x
    for (i, j), r in casamentos.items():
        for a, b in r["pares"]:
            ra, rb = achar(base[i] + a), achar(base[j] + b)
            if ra != rb:
                pai[ra] = rb
    grupos = {}
    for (i, j), r in casamentos.items():
        for a, b in r["pares"]:
            for img, kp in ((i, a), (j, b)):
                grupos.setdefault(achar(base[img] + kp), {}).setdefault(img, set()).add(int(kp))
    out = []
    for obs in grupos.values():
        if len(obs) < 2 or any(len(s) > 1 for s in obs.values()):   # 2 pontos da mesma foto na mesma trilha = casamento errado
            continue
        out.append({img: next(iter(s)) for img, s in obs.items()})
    return out


# ===================================================================== câmeras
def _K(f, foto):
    return np.array([[f, 0, foto.W / 2.0], [0, f, foto.H / 2.0], [0, 0, 1]], np.float64)


def _triangular(obs_pts, Ps):
    """DLT de várias vistas. obs_pts: [(x, y) normalizados], Ps: [3x4]."""
    A = []
    for (x, y), P in zip(obs_pts, Ps):
        A.append(x * P[2] - P[0])
        A.append(y * P[2] - P[1])
    _, _, Vt = np.linalg.svd(np.asarray(A))
    X = Vt[-1]
    return X[:3] / X[3] if abs(X[3]) > 1e-12 else None


class FalhaCaptura(ValueError):
    """Falha de captura, com código estável e contadores observados (sem alterar a decisão)."""
    def __init__(self, codigo, mensagem, diagnostico):
        super().__init__(mensagem)
        self.codigo = codigo
        self.diagnostico = dict(diagnostico)


def _falha_semente(diag):
    tentadas = diag["pares_tentados"]
    if tentadas and diag["homografia"] == tentadas:
        return FalhaCaptura("planaridade_dominante",
                            "Os pares iniciais avaliados são predominantemente planares (homografia alta). "
                            "Fotografe também um canto e outra face, deslocando a câmera ao redor do objeto "
                            "com sobreposição entre as fotos; repetir a mesma fachada pode não ajudar.",
                            diag)
    return FalhaCaptura("geometria_inicial_insuficiente",
                        "Não consegui iniciar uma reconstrução com suporte geométrico suficiente "
                        "(pares planares: %d; matriz essencial inválida: %d; pose insuficiente: %d; "
                        "poucas trilhas trianguladas: %d). Fotografe de posições diferentes, com sobreposição "
                        "e detalhes nítidos visíveis em várias imagens." %
                        (diag["homografia"], diag["essencial"], diag["pose"], diag["trilhas"]), diag)


class Cena:
    def __init__(self, fotos, trilhas_, focos, foco_livre=False):
        self.fotos, self.trilhas, self.focos = fotos, trilhas_, focos      # focos: {grupo: f em px}
        self.foco_livre = foco_livre    # False = foco fica no chute inicial (soltar deixa o foco escorregar e a escala sai errada)
        self.X = {}                                                         # trilha -> ponto 3D
        self.diagnostico_semente = None

    def K(self, i):
        return _K(self.focos[self.fotos[i].grupo], self.fotos[i])

    def norm(self, i, kp):
        K = self.K(i)
        p = self.fotos[i].kp[kp]
        return ((p[0] - K[0, 2]) / K[0, 0], (p[1] - K[1, 2]) / K[1, 1])

    def erro_px(self, i, X, kp):
        f = self.fotos[i]
        q = f.R @ X + f.t
        if q[2] <= 1e-6:
            return 1e9
        K = self.K(i)
        u, v = K[0, 0] * q[0] / q[2] + K[0, 2], K[1, 1] * q[1] / q[2] + K[1, 2]
        p = f.kp[kp]
        return math.hypot(u - p[0], v - p[1])

    def triangular_trilhas(self, angulo_min=1.5, so_novas=True):
        n_novas = 0
        for ti, tr in enumerate(self.trilhas):
            if so_novas and ti in self.X:
                continue
            regs = [(i, kp) for i, kp in tr.items() if self.fotos[i].registrada]
            if len(regs) < 2:
                continue
            Ps = [np.hstack([self.fotos[i].R, self.fotos[i].t.reshape(3, 1)]) for i, _ in regs]
            X = _triangular([self.norm(i, kp) for i, kp in regs], Ps)
            if X is None or not np.all(np.isfinite(X)):
                continue
            errs = [self.erro_px(i, X, kp) for i, kp in regs]
            if max(errs) > ERRO_REPROJ_PX:
                continue
            cs = [self.fotos[i].centro() for i, _ in regs]
            raios = [(X - c) / (np.linalg.norm(X - c) + 1e-12) for c in cs]
            ang = max(math.degrees(math.acos(np.clip(np.dot(raios[a], raios[b]), -1, 1)))
                      for a in range(len(raios)) for b in range(a + 1, len(raios)))
            if ang < angulo_min:
                continue
            self.X[ti] = X
            n_novas += 1
        return n_novas

    def iniciar(self, casamentos):
        """Melhor par para começar: muitos pontos casados e pouca 'homografia' (= base boa entre as câmeras)."""
        ordem = sorted(casamentos.items(), key=lambda kv: -len(kv[1]["pares"]) * (1.2 - min(1.0, kv[1]["razao_h"])))
        diag = dict(pares_disponiveis=len(ordem), pares_tentados=0, homografia=0,
                    essencial=0, pose=0, trilhas=0, sementes_aceitas=0)
        self.diagnostico_semente = diag
        for (i, j), r in ordem[:12]:
            diag["pares_tentados"] += 1
            if r["razao_h"] > 0.92:
                diag["homografia"] += 1
                continue
            Ki, Kj = self.K(i), self.K(j)
            pi = cv2.undistortPoints(self.fotos[i].kp[r["pares"][:, 0]].reshape(-1, 1, 2), Ki, None).reshape(-1, 2)
            pj = cv2.undistortPoints(self.fotos[j].kp[r["pares"][:, 1]].reshape(-1, 1, 2), Kj, None).reshape(-1, 2)
            E, ok = cv2.findEssentialMat(pi, pj, np.eye(3), cv2.RANSAC, 0.999, 1.5 / Ki[0, 0])
            if E is None or E.shape != (3, 3):
                diag["essencial"] += 1
                continue
            n, R, t, okp = cv2.recoverPose(E, pi, pj, np.eye(3), mask=ok)
            if n < MIN_INLIERS_PAR:
                diag["pose"] += 1
                continue
            fi, fj = self.fotos[i], self.fotos[j]
            fi.R, fi.t = np.eye(3), np.zeros(3)
            fj.R, fj.t = R, t.ravel()
            self.X = {}
            novas = self.triangular_trilhas(angulo_min=2.0)
            if novas >= 30:
                diag["sementes_aceitas"] += 1
                return i, j, novas
            diag["trilhas"] += 1
            fi.R = fi.t = fj.R = fj.t = None
        return None

    def registrar_proxima(self):
        cont = {}
        for ti, X in self.X.items():
            for i in self.trilhas[ti]:
                if not self.fotos[i].registrada:
                    cont[i] = cont.get(i, 0) + 1
        for i, n in sorted(cont.items(), key=lambda kv: -kv[1]):
            if n < 12:
                break
            obj, img = [], []
            for ti, X in self.X.items():
                kp = self.trilhas[ti].get(i)
                if kp is not None:
                    obj.append(X)
                    img.append(self.fotos[i].kp[kp])
            obj, img = np.asarray(obj, np.float64), np.asarray(img, np.float64)
            K = self.K(i)
            ok, rv, tv, inl = cv2.solvePnPRansac(obj, img, K, None, iterationsCount=3000, reprojectionError=6.0, confidence=0.999,
                                                 flags=cv2.SOLVEPNP_EPNP)
            if not ok or inl is None or len(inl) < 12 or len(inl) < 0.25 * len(obj):
                continue
            inl = inl.ravel()
            rv, tv = cv2.solvePnPRefineLM(obj[inl], img[inl], K, None, rv, tv)
            self.fotos[i].R, self.fotos[i].t = cv2.Rodrigues(rv)[0], tv.ravel()
            return i, len(inl)
        return None

    def ajuste_de_feixes(self, max_pontos=6000, voltas=40, focos_livres=None):
        """Ajusta câmeras, distância focal (uma por grupo: fotos / cada vídeo) e pontos juntos, minimizando o erro em px."""
        if focos_livres is None:
            focos_livres = self.foco_livre is True
        regs = [i for i, f in enumerate(self.fotos) if f.registrada]
        idx_cam = {i: k for k, i in enumerate(regs)}
        grupos = sorted({self.fotos[i].grupo for i in regs})
        idx_g = {g: k for k, g in enumerate(grupos)}
        tis = sorted(self.X, key=lambda ti: -len(self.trilhas[ti]))[:max_pontos]
        idx_p = {ti: k for k, ti in enumerate(tis)}
        obs_c, obs_p, obs_uv, obs_g, obs_cxy = [], [], [], [], []
        for ti in tis:
            for i, kp in self.trilhas[ti].items():
                if i in idx_cam:
                    f = self.fotos[i]
                    obs_c.append(idx_cam[i]); obs_p.append(idx_p[ti]); obs_uv.append(f.kp[kp]); obs_g.append(idx_g[f.grupo])
                    obs_cxy.append((f.W / 2.0, f.H / 2.0))
        if len(obs_c) < 20:
            return None
        obs_c, obs_p, obs_g = np.array(obs_c), np.array(obs_p), np.array(obs_g)
        obs_uv, obs_cxy = np.array(obs_uv, np.float64), np.array(obs_cxy, np.float64)
        nc, ng, npt = len(regs), len(grupos), len(tis)
        x0 = np.concatenate([np.concatenate([cv2.Rodrigues(self.fotos[i].R)[0].ravel(), self.fotos[i].t]) for i in regs] +
                            [np.log([self.focos[g] for g in grupos])] + [np.concatenate([self.X[ti] for ti in tis])])

        def residuos(x):
            cam = x[:6 * nc].reshape(nc, 6)
            fg = np.exp(x[6 * nc:6 * nc + ng])
            P = x[6 * nc + ng:].reshape(npt, 3)
            rv, tv = cam[obs_c, :3], cam[obs_c, 3:]
            th = np.linalg.norm(rv, axis=1, keepdims=True)
            k = rv / np.maximum(th, 1e-12)
            X = P[obs_p]
            c, s = np.cos(th), np.sin(th)
            Xr = X * c + np.cross(k, X) * s + k * (k * X).sum(1, keepdims=True) * (1 - c)    # Rodrigues vetorizado
            q = Xr + tv
            z = np.where(np.abs(q[:, 2]) < 1e-6, 1e-6, q[:, 2])
            f = fg[obs_g]
            u = f * q[:, 0] / z + obs_cxy[:, 0]
            v = f * q[:, 1] / z + obs_cxy[:, 1]
            return np.concatenate([u - obs_uv[:, 0], v - obs_uv[:, 1]])

        m = len(obs_c)
        A = lil_matrix((2 * m, len(x0)), dtype=np.int8)
        r = np.arange(m)
        for s in range(6):
            A[r, 6 * obs_c + s] = 1
            A[m + r, 6 * obs_c + s] = 1
        if focos_livres:
            A[r, 6 * nc + obs_g] = 1
            A[m + r, 6 * nc + obs_g] = 1
        for s in range(3):
            A[r, 6 * nc + ng + 3 * obs_p + s] = 1
            A[m + r, 6 * nc + ng + 3 * obs_p + s] = 1
        antes = float(np.median(np.abs(residuos(x0))))
        sol = least_squares(residuos, x0, jac_sparsity=A, loss="huber", f_scale=2.0, x_scale="jac", max_nfev=voltas, method="trf")
        x = sol.x
        cam = x[:6 * nc].reshape(nc, 6)
        for k, i in enumerate(regs):
            self.fotos[i].R, self.fotos[i].t = cv2.Rodrigues(cam[k, :3])[0], cam[k, 3:].copy()
        if focos_livres:
            for g, lf in zip(grupos, x[6 * nc:6 * nc + ng]):
                f_novo = float(np.exp(lf))
                ref = 0.9 * max(max(f.W, f.H) for f in self.fotos if f.grupo == g)
                self.focos[g] = float(np.clip(f_novo, 0.35 * ref, 3.0 * ref))
        P = x[6 * nc + ng:].reshape(npt, 3)
        for k, ti in enumerate(tis):
            self.X[ti] = P[k].copy()
        depois = float(np.median(np.abs(residuos(sol.x))))
        return dict(erro_mediano_px_antes=round(antes, 3), erro_mediano_px_depois=round(depois, 3), observacoes=m, pontos=npt)

    def limpar_pontos(self):
        tira = [ti for ti, X in self.X.items()
                if max(self.erro_px(i, X, kp) for i, kp in self.trilhas[ti].items() if self.fotos[i].registrada) > ERRO_REPROJ_PX]
        for ti in tira:
            del self.X[ti]
        return len(tira)


def achar_cameras(fotos, ao_progredir=None, foco_rel=0.9, foco_livre=None, cache=None):
    """Pontos -> casamentos -> câmeras + nuvem esparsa. Devolve (Cena, relatório).
    foco_livre: False = foco fixo no chute; "fim" = fixo enquanto as câmeras entram e solto no ajuste final; True = sempre solto."""
    foco_livre = os.environ.get("SCAN3D_FOCO", "fim") if foco_livre is None else foco_livre
    foco_livre = {"sim": True, "nao": False}.get(foco_livre, foco_livre)
    log = ao_progredir or (lambda s: None)
    t0 = time.time()
    estat_cache = None
    if cache is None:
        caracteristicas(fotos)
    else:
        estat_cache = cache.aplicar(fotos, caracteristicas)
        log('RootSIFT: %d imagens reutilizadas, %d calculadas' % (estat_cache['reutilizadas'], estat_cache['calculadas']))
    log("pontos marcantes: %s por foto (mediana)" % int(np.median([len(f.kp) for f in fotos])))
    cas = casar_todos(fotos, log)
    log("pares de fotos que casaram: %d" % len(cas))
    if not cas:
        raise FalhaCaptura("sem_pares",
                           "Nenhum par de fotos casou. Confira nitidez, detalhes visíveis e sobreposição entre imagens; "
                           "objetos lisos ou reflexos também podem dificultar a correspondência.",
                           dict(pares_disponiveis=0, pares_tentados=0))
    trs = trilhas(fotos, cas)
    focos = {}
    for f in fotos:
        focos.setdefault(f.grupo, foco_rel * max(f.W, f.H))
    cena = Cena(fotos, trs, focos, foco_livre)
    ini = cena.iniciar(cas)
    if ini is None:
        raise _falha_semente(cena.diagnostico_semente)
    log("começo: fotos %s e %s, %d pontos 3D" % (fotos[ini[0]].nome, fotos[ini[1]].nome, ini[2]))
    cena.ajuste_de_feixes(voltas=30)
    while True:
        r = cena.registrar_proxima()
        if r is None:
            break
        cena.triangular_trilhas()
        n_reg = sum(f.registrada for f in fotos)
        if n_reg <= 8 or n_reg % 4 == 0:
            cena.ajuste_de_feixes(voltas=20)
            cena.limpar_pontos()
        log("foto %s encaixada (%d pontos); %d de %d fotos com câmera" % (fotos[r[0]].nome, r[1], n_reg, len(fotos)))
    cena.triangular_trilhas(so_novas=True)
    # foco: preso no chute enquanto as câmeras vão entrando (com poucas fotos ele escorrega); com todas dentro dá para soltar
    soltar = cena.foco_livre == "fim" and sum(f.registrada for f in fotos) >= 8
    aj = cena.ajuste_de_feixes(voltas=60, focos_livres=soltar or None)
    cena.limpar_pontos()
    cena.triangular_trilhas(so_novas=True)
    aj2 = cena.ajuste_de_feixes(voltas=40, focos_livres=soltar or None)
    regs = [f for f in fotos if f.registrada]
    rel = dict(fotos=len(fotos), fotos_com_camera=len(regs), fora=[f.nome for f in fotos if not f.registrada],
               pares_casados=len(cas), trilhas=len(trs), pontos_3d=len(cena.X), ajuste=aj2 or aj,
               focos_px={g: round(v, 1) for g, v in cena.focos.items()}, segundos=round(time.time() - t0, 1))
    rel["diagnostico_semente"] = dict(cena.diagnostico_semente)
    if estat_cache is not None:
        rel['cache_sift'] = estat_cache
    return cena, rel


# ===================================================================== orientação, forma e malha
def orientar(cena):
    """Gira o mundo para Y para cima (média do 'para cima' das câmeras) e Z para a 1ª foto (frente). Devolve (Rw, centro)."""
    regs = [f for f in cena.fotos if f.registrada]
    cima = -np.mean([f.R[1] for f in regs], axis=0)
    cima /= np.linalg.norm(cima) + 1e-12
    P = np.array(list(cena.X.values())) if cena.X else np.array([f.centro() for f in regs])
    centro = np.median(P, axis=0)
    frente = regs[0].centro() - centro
    frente -= cima * np.dot(frente, cima)
    if np.linalg.norm(frente) < 1e-9:
        frente = np.cross(cima, [1, 0, 0])
    frente /= np.linalg.norm(frente)
    x = np.cross(cima, frente)
    Rw = np.stack([x, cima, frente])          # linhas: eixos do SCAN3D (x, y para cima, z frente) no mundo da fotogrametria
    return Rw, centro


TOLERA = 0         # quantas fotos podem discordar de um voxel (None = pelo número de vistas; 0 venceu no gabarito 06/12)
SIGMA = 0.8        # alisamento do campo antes da malha (voxels)
SUAVIZAR = 3       # voltas de suavização da malha
RAIOS_LIVRES = None   # 06/12: cavar cavidades pelos raios câmera->ponto. Piorou o BMO (26,3 -> 16,8/23,6%) e mal mexeu no robô: só o laço liga
FECHAR_BURACOS = True   # 06/12: buraco por dentro do recorte é cavidade, não furo (o BMO saía com a tela vazada)
RETIFICAR = None   # dict de retificar.retificar_planos (None = desligado; o laço professor/aluno decide)
FOLGA_PX = 0.0     # px de folga na borda do recorte (0 venceu no gabarito 06/12)


def _carvar(cena, Rw, centro, minimo, maximo, res, folga_px=None):
    folga_px = FOLGA_PX if folga_px is None else folga_px
    regs = [f for f in cena.fotos if f.registrada]
    g = M.Grade(minimo, maximo, res=res, folga=0.0)
    X, Y, Z = g.pontos()
    P = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    del X, Y, Z
    Pw = P @ Rw + centro                       # coords do SCAN3D -> mundo da fotogrametria
    fora = np.zeros(len(P), np.int16)
    visto = np.zeros(len(P), np.int16)
    for f in regs:
        K = cena.K(cena.fotos.index(f))
        q = Pw @ f.R.T + f.t
        z = q[:, 2]
        frente = z > 1e-6
        u = np.full(len(P), -1.0)
        v = np.full(len(P), -1.0)
        u[frente] = K[0, 0] * q[frente, 0] / z[frente] + K[0, 2]
        v[frente] = K[1, 1] * q[frente, 1] / z[frente] + K[1, 2]
        ui, vi = np.round(u).astype(np.int64), np.round(v).astype(np.int64)
        dentro_quadro = frente & (ui >= 0) & (vi >= 0) & (ui < f.W) & (vi < f.H)
        if f.dt_fora is None or getattr(f, "dt_buracos", None) != FECHAR_BURACOS:
            mk = f.mascara.astype(bool)
            if FECHAR_BURACOS:      # vão fechado por dentro do recorte (fenda da tela, furo de botão) não é furo que atravessa
                mk = ndimage.binary_fill_holes(mk)
            f.dt_fora = cv2.distanceTransform((~mk).astype(np.uint8), cv2.DIST_L2, 3)
            f.dt_buracos = FECHAR_BURACOS
        d = np.full(len(P), 0.0)
        d[dentro_quadro] = f.dt_fora[vi[dentro_quadro], ui[dentro_quadro]]
        visto += dentro_quadro
        fora += dentro_quadro & (d > folga_px)
    n = len(regs)
    tolera = TOLERA if TOLERA is not None else (0 if n <= 6 else (1 if n <= 20 else 2))   # recorte imperfeito numa foto não come o objeto
    occ = (visto >= min(2, n)) & (fora <= tolera)
    return g, occ.reshape(g.forma)


def _raios_livres(cena, Rw, centro, g, vol, margem_voxels=2.5, min_raios=2, min_fotos_ponto=3, amostras=320):
    """CAVAR PELA VISÃO (06/12): se a câmera C enxergou o ponto X, o caminho de C até X está VAZIO. A silhueta não vê
    cavidade (o fundo da tela do BMO, o vão entre as pernas visto de frente); os pontos 3D achados lá dentro veem.
    Voxel cruzado por 'min_raios' raios ou mais (antes de chegar a 'margem_voxels' do ponto) sai do volume."""
    if not cena.X:
        return vol, 0
    conta = np.zeros(vol.shape, np.int32)
    passo = g.passo
    ini, fim = [], []
    for ti, X in cena.X.items():
        obs = [i for i in cena.trilhas[ti] if cena.fotos[i].registrada]
        if len(obs) < min_fotos_ponto:
            continue
        Xs = (X - centro) @ Rw.T
        for i in obs:
            C = (cena.fotos[i].centro() - centro) @ Rw.T
            d = Xs - C
            L = float(np.linalg.norm(d))
            if L <= margem_voxels * passo * 2:
                continue
            ini.append(C)
            fim.append(Xs - d / L * margem_voxels * passo)
    if not ini:
        return vol, 0
    ini, fim = np.asarray(ini), np.asarray(fim)
    # só o trecho do raio que cai dentro da caixa da grade (o resto é ar longe do objeto)
    lo, hi = g.minimo, g.minimo + (np.array(vol.shape) - 1) * passo
    d = fim - ini
    with np.errstate(divide="ignore", invalid="ignore"):
        t1, t2 = (lo - ini) / d, (hi - ini) / d
    te = np.nan_to_num(np.minimum(t1, t2), nan=-np.inf).max(1).clip(0, 1)
    ts = np.nan_to_num(np.maximum(t1, t2), nan=np.inf).min(1).clip(0, 1)
    ok = ts > te
    ini, fim = ini[ok] + d[ok] * te[ok, None], ini[ok] + d[ok] * ts[ok, None]
    if not len(ini):
        return vol, 0
    amostras = int(np.clip(np.linalg.norm(fim - ini, axis=1).max() / (0.5 * passo), 8, 1200))
    t = np.linspace(0.0, 1.0, amostras)
    lote = max(1, 2_000_000 // amostras)
    for k in range(0, len(ini), lote):
        a, b = ini[k:k + lote], fim[k:k + lote]
        Q = a[:, None, :] + (b - a)[:, None, :] * t[None, :, None]
        ijk = np.floor((Q - g.minimo) / passo + 0.5).astype(np.int64).reshape(-1, 3)
        ok = np.all((ijk >= 0) & (ijk < np.array(vol.shape)), axis=1)
        ijk = ijk[ok]
        # cada raio conta 1 vez por voxel
        rid = np.repeat(np.arange(len(a)), amostras)[ok]
        lin = np.ravel_multi_index(ijk.T, vol.shape)
        par = np.unique(rid.astype(np.int64) * vol.size + lin) % vol.size
        np.add.at(conta.reshape(-1), par, 1)
    tira = vol & (conta >= min_raios)
    vol = vol & ~tira
    return vol, int(tira.sum())


def _maior_pedaco(vol):
    lab, n = ndimage.label(vol)
    if n <= 1:
        return vol
    tam = ndimage.sum(vol, lab, range(1, n + 1))
    return lab == (1 + int(np.argmax(tam)))


def colorir(malha, cena, Rw, centro, escala):
    """Cor de cada ponto: média das fotos que o veem de frente e sem estar escondido; evidência 0 = visto, 2 = nenhuma foto viu."""
    n = malha.normais_vertices()
    V = malha.v.astype(np.float64)
    Vw = (V / escala) @ Rw + centro
    nw = n @ Rw
    acum = np.zeros((len(V), 3))
    peso = np.zeros(len(V))
    vistos = np.zeros(len(V), np.int32)
    tam = float(np.ptp(Vw, axis=0).max()) + 1e-9
    for i, f in enumerate(cena.fotos):
        if not f.registrada:
            continue
        K = cena.K(i)
        q = Vw @ f.R.T + f.t
        z = q[:, 2]
        C0 = f.centro()
        dirc = C0 - Vw
        dirc /= np.linalg.norm(dirc, axis=1, keepdims=True) + 1e-12
        de_frente = (nw * dirc).sum(1)
        ok = (z > 1e-6) & (de_frente > 0.15)
        u = np.where(ok, K[0, 0] * q[:, 0] / np.where(ok, z, 1) + K[0, 2], -1)
        v = np.where(ok, K[1, 1] * q[:, 1] / np.where(ok, z, 1) + K[1, 2], -1)
        ui, vi = np.round(u).astype(np.int64), np.round(v).astype(np.int64)
        ok &= (ui >= 0) & (vi >= 0) & (ui < f.W) & (vi < f.H)
        b = 3
        zb = np.full(((f.H + b - 1) // b, (f.W + b - 1) // b), np.inf)
        np.minimum.at(zb, (vi[ok] // b, ui[ok] // b), z[ok])
        vis = ok.copy()
        vis[ok] = z[ok] <= zb[vi[ok] // b, ui[ok] // b] + 0.025 * tam
        vistos += vis
        if vis.any():
            c = f.img[vi[vis], ui[vis]][:, ::-1].astype(np.float64)
            w = de_frente[vis] ** 2
            acum[vis] += c * w[:, None]
            peso[vis] += w
    malha.evidencia = np.where(vistos > 0, 0, 2).astype(np.uint8)
    tem = peso > 0
    cores = np.full((len(V), 3), 200.0)
    if tem.any():
        cores[tem] = acum[tem] / peso[tem, None]
        if (~tem).any():
            from scipy.spatial import cKDTree
            _, idx = cKDTree(V[tem]).query(V[~tem])
            cores[~tem] = cores[tem][idx]
    return cores.astype(np.uint8), round(100 * float(tem.mean()), 1) if len(tem) else 0.0


def escala_pelas_medidas(caixa_unid, medidas):
    """caixa_unid = (largura x, altura y, profundidade z) na unidade da fotogrametria; medidas = {altura_mm, largura_mm,
    profundidade_mm} (qualquer uma, medida ou chutada). Devolve (escala, de_onde, diferencas)."""
    nomes = (("largura_mm", 0), ("altura_mm", 1), ("profundidade_mm", 2))
    dadas = {k: float(medidas[k]) for k, _ in nomes if medidas.get(k) not in (None, "", 0) and float(medidas[k]) > 0}
    if not dadas:
        return 100.0 / max(caixa_unid[1], 1e-9), "sem medida: supus 100 mm de altura (dê a altura real para a escala certa)", {}
    razoes = {k: v / max(caixa_unid[i], 1e-9) for k, i in nomes for kk, v in dadas.items() if kk == k}
    escala = float(np.median(list(razoes.values())))
    dif = {k: round(100.0 * (caixa_unid[i] * escala - dadas[k]) / dadas[k], 1) for k, i in nomes if k in dadas}
    return escala, "pela(s) medida(s): %s" % ", ".join("%s = %g mm" % (k.replace("_mm", ""), v) for k, v in dadas.items()), dif


def reconstruir(cena, medidas=None, res=None, ao_progredir=None, nome="escaneado"):
    """Câmeras achadas -> escultura pelas silhuetas -> malha fechada em mm (Y para cima). Devolve (Malha, relatório)."""
    log = ao_progredir or (lambda s: None)
    t0 = time.time()
    regs = [f for f in cena.fotos if f.registrada]
    if len(regs) < 3:
        raise ValueError("só %d foto(s) ganharam câmera; preciso de 3 ou mais de ângulos diferentes" % len(regs))
    Rw, centro = orientar(cena)
    P = (np.array(list(cena.X.values())) - centro) @ Rw.T
    lo, hi = np.percentile(P, 2, axis=0), np.percentile(P, 98, axis=0)
    tam = hi - lo
    lo, hi = lo - 0.35 * tam.max(), hi + 0.35 * tam.max()
    # RESOLUÇÃO cresce com o número de vistas (cada foto a mais corta a pedra mais justo, então vale uma grade mais fina)
    if res is None:
        res = int(np.clip(72 + 6 * len(regs), 96, 220))
    g, vol = _carvar(cena, Rw, centro, lo, hi, max(48, int(res * 0.5)))         # 1ª passada grossa acha a caixa do objeto
    if not vol.any():
        raise ValueError("as silhuetas não concordam com as câmeras (o volume sumiu): recorte errado em alguma foto?")
    vol = _maior_pedaco(vol)
    idx = np.argwhere(vol)
    lo2 = g.minimo + (idx.min(0) - 2) * g.passo
    hi2 = g.minimo + (idx.max(0) + 2) * g.passo
    g, vol = _carvar(cena, Rw, centro, lo2, hi2, res)
    # CHÃO: as fotos quase sempre são de cima ou do lado, então ninguém vê a sola e a escultura escorre em cone para baixo.
    # O ponto 3D mais baixo achado no objeto marca a base; abaixo dele (com folga de 2 voxels) é corte.
    chao = float(np.percentile(P[:, 1], 0.5)) - 2 * g.passo
    camada = int(np.floor((chao - g.minimo[1]) / g.passo))
    cortou_chao = 0
    if 0 < camada < vol.shape[1]:
        cortou_chao = int(vol[:, :camada].sum())
        vol[:, :camada] = False
    livres = 0
    if RAIOS_LIVRES:
        vol, livres = _raios_livres(cena, Rw, centro, g, vol, **RAIOS_LIVRES)
    vol = _maior_pedaco(vol)
    if vol.sum() < 30:
        raise ValueError("sobrou quase nada depois de cortar pelas silhuetas: confira o recorte das fotos")
    idx = np.argwhere(vol)
    caixa_unid = (idx.max(0) - idx.min(0) + 1) * g.passo
    escala, de_onde, dif = escala_pelas_medidas(caixa_unid, medidas or {})
    den = ndimage.distance_transform_edt(vol)
    fora = ndimage.distance_transform_edt(~vol)
    g.valores = ndimage.gaussian_filter(((fora - den) * g.passo).astype(np.float32), SIGMA)
    malha = M.malha_de_grade(g, suavizar=SUAVIZAR, nome=nome)
    malha.v = (malha.v * escala).astype(np.float32)
    retif = None
    if RETIFICAR:                                    # faces retas do objeto voltam a ser retas (retificar.py)
        from . import retificar as RT
        retif = RT.retificar_planos(malha, **RETIFICAR)
    malha.cores, cobertura = colorir(malha, cena, Rw, centro, escala)
    ymin = float(malha.v[:, 1].min())
    malha.v[:, 1] -= ymin                            # base no chão (y = 0), pronto para a mesa da impressora
    cx = (malha.v[:, 0].min() + malha.v[:, 0].max()) / 2
    cz = (malha.v[:, 2].min() + malha.v[:, 2].max()) / 2
    malha.v[:, 0] -= cx
    malha.v[:, 2] -= cz
    ev = malha.evidencia
    caixa_mm = [round(float(x), 1) for x in np.ptp(malha.v, axis=0)]
    rel = dict(vistas_usadas=len(regs), grade=list(g.forma), passo_mm=round(g.passo * escala, 3), escala=de_onde,
               diferenca_das_medidas_pct=dif, tamanho_mm=dict(largura=caixa_mm[0], altura=caixa_mm[1], profundidade=caixa_mm[2]),
               cor_cobertura_pct=cobertura, evidencia=dict(observado_pct=round(100 * float((ev == 0).mean()), 1),
                                                          desconhecido_pct=round(100 * float((ev == 2).mean()), 1)),
               chao_cortado_voxels=cortou_chao, cavado_pelos_raios_voxels=livres, planos_retificados=retif, fechada=bool(malha.fechada()), malha=malha.resumo(), segundos=round(time.time() - t0, 1))
    log("forma: grade %s, %s mm por voxel; %s" % ("×".join(map(str, g.forma)), rel["passo_mm"], de_onde))
    cena.orientacao = (Rw, centro, escala, cx, cz, -ymin)
    return malha, rel


def nuvem_em_mm(cena, malha_v_min_y=0.0):
    """Pontos 3D achados (nuvem esparsa) nas coordenadas finais da malha, para mostrar e conferir."""
    if not getattr(cena, "orientacao", None) or not cena.X:
        return np.zeros((0, 3), np.float32)
    Rw, centro, escala, cx, cz, dy = cena.orientacao
    P = (np.array(list(cena.X.values())) - centro) @ Rw.T * escala + np.array([-cx, dy, -cz])
    return P.astype(np.float32)


def escanear(fotos=(), videos=(), medidas=None, pasta_saida=None, res=None, ao_progredir=None, nome="escaneado", cache_dir=None):
    """Tudo de uma vez: entradas -> câmeras -> forma -> arquivos. fotos/videos no formato de preparar_entradas."""
    log = ao_progredir or (lambda s: None)
    t0 = time.time()
    lista = preparar_entradas(fotos, videos, ao_progredir=log)
    if len(lista) < 3:
        raise ValueError("preciso de pelo menos 3 imagens do objeto (fotos ou quadros de vídeo) com ângulos diferentes")
    log("%d imagens recortadas; achando a câmera de cada uma" % len(lista))
    cache = None
    if cache_dir is not None:
        import hashlib
        from pathlib import Path
        from qualidade.checkpoints import CacheSIFT
        versao = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        cache = CacheSIFT(cache_dir, versao + ':' + cv2.__version__ + ':' + np.__version__)
    cena, rel_cam = achar_cameras(lista, log, cache=cache)
    malha, rel = reconstruir(cena, medidas, res, log, nome)
    rel["cameras"] = rel_cam
    rel["vistas"] = [dict(nome=f.nome, grupo=f.grupo, camera=f.registrada, confianca_recorte=round(f.confianca, 2)) for f in lista]
    if pasta_saida:
        os.makedirs(pasta_saida, exist_ok=True)
        rel["arquivos"] = M.exportar_tudo(malha, pasta_saida, nome, formatos=("stl", "obj", "ply", "json"))
        nuvem = nuvem_em_mm(cena)
        if len(nuvem):
            with open(os.path.join(pasta_saida, nome + "_pontos.ply"), "w", encoding="ascii") as fh:
                fh.write("ply\nformat ascii 1.0\nelement vertex %d\nproperty float x\nproperty float y\nproperty float z\nend_header\n" % len(nuvem))
                np.savetxt(fh, nuvem, fmt="%.3f")
            rel["arquivos"]["pontos"] = os.path.join(pasta_saida, nome + "_pontos.ply")
        cams = []
        Rw, centro, escala, cx, cz, dy = cena.orientacao
        for f in lista:
            if f.registrada:
                c = (f.centro() - centro) @ Rw.T * escala
                cams.append(dict(nome=f.nome, centro_mm=[round(float(c[0] - cx), 1), round(float(c[1] + dy), 1), round(float(c[2] - cz), 1)]))
        rel["cameras_mm"] = cams
        with open(os.path.join(pasta_saida, "relatorio_fotogrametria.json"), "w", encoding="utf-8") as fh:
            json.dump(rel, fh, ensure_ascii=False, indent=1, default=str)
    rel["segundos_total"] = round(time.time() - t0, 1)
    return malha, rel, cena

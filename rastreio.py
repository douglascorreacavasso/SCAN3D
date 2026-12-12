# -*- coding: utf-8 -*-
"""SCAN3D — RASTREIO DE OBJETO em vídeo (ou pasta de quadros).

Escrito pelo Claude em 17/11/2026 (infraestrutura). Sem modelo baixado: três opiniões que se conferem.
  1. fluxo óptico (Lucas-Kanade) nos cantos bons de dentro do objeto -> movimento, escala e giro (RANSAC);
  2. comparação de modelo (correlação normalizada) perto de onde o objeto deveria estar, em 3 escalas;
  3. se os dois falham por alguns quadros: "perdido" e busca na imagem inteira até reencontrar.
O mapa de calor do movimento segue a ideia do OTA (verdades.achar_movimento: diferença entre quadros seguidos).
Os quadros são lidos um por vez (nunca o vídeo inteiro na memória).
"""
import glob
import math
import os

import cv2
import numpy as np

LADO_MAX = 960            # quadros maiores são reduzidos para a conta (a caixa volta no tamanho real)
EXT_IMG = (".png", ".jpg", ".jpeg", ".bmp", ".webp")


# ===================================================================== leitura de vídeo, um quadro por vez
def quadros(fonte, passo=1, max_quadros=100000, inicio=0):
    """Gera (indice, tempo_s, quadro_bgr) de um .mp4/.avi/.mkv, de uma pasta de imagens ou de uma lista de caminhos."""
    passo = max(1, int(passo))
    max_quadros = max(1, min(int(max_quadros), 1_000_000))
    if isinstance(fonte, (list, tuple)):
        lista = list(fonte)
    elif os.path.isdir(str(fonte)):
        lista = sorted(f for f in glob.glob(os.path.join(str(fonte), "*")) if f.lower().endswith(EXT_IMG))
    else:
        lista = None
    if lista is not None:
        n = 0
        for i in range(int(inicio), len(lista), passo):
            im = cv2.imdecode(np.fromfile(lista[i], np.uint8), cv2.IMREAD_COLOR) if isinstance(lista[i], str) else lista[i]
            if im is None:
                continue
            yield i, float(i), im
            n += 1
            if n >= max_quadros:
                return
        return
    if not os.path.isfile(str(fonte)):
        raise FileNotFoundError("vídeo não encontrado: %s" % fonte)
    cap = cv2.VideoCapture(str(fonte))
    if not cap.isOpened():
        raise ValueError("não consegui abrir o vídeo (formato ou arquivo quebrado)")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    if not (0 < fps < 1000):
        fps = 30.0
    i, n = 0, 0
    try:
        while True:
            ok, im = cap.read()
            if not ok or im is None:
                break
            if i >= inicio and (i - inicio) % passo == 0:
                yield i, i / fps, im
                n += 1
                if n >= max_quadros:
                    break
            i += 1
    finally:
        cap.release()


def _reduzir(im):
    h, w = im.shape[:2]
    e = min(1.0, LADO_MAX / float(max(h, w)))
    return (cv2.resize(im, (int(w * e), int(h * e)), interpolation=cv2.INTER_AREA) if e < 1 else im), e


# ===================================================================== rastreador
SUAVIZAR_CINZA = False       # 25/11: tira o ruído fino antes do fluxo e do modelo (fundo com textura + ruído)
SEGURAR_NA_OCLUSAO = False   # 25/11: perdido + fluxo sem confirmação do modelo = fica na previsão
LIMIAR_REENCONTRO = 0.6      # antes 0,6


def _cinza(im):
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    return cv2.GaussianBlur(g, (5, 5), 0) if SUAVIZAR_CINZA else g

class Rastreador:
    def __init__(self, quadro, caixa=None, ponto=None, mascara=None):
        """caixa (x, y, w, h) no quadro real. Sem caixa: usa o contorno (clique em `ponto`, ou objeto em destaque)."""
        from . import contorno as C
        im, self.e = _reduzir(quadro)
        self.H, self.W = im.shape[:2]
        if caixa is None:
            r = C.segmentar(quadro, ponto=ponto)
            caixa = r["caixa"]
            mascara = r["mascara"]
        x, y, w, h = [float(v) * self.e for v in caixa]
        if w < 4 or h < 4:
            raise ValueError("caixa pequena demais para rastrear")
        self.caixa = np.array([x, y, w, h], np.float64)
        self.vel = np.zeros(2)
        self.cinza_ant = _cinza(im)
        self.mask = None
        if mascara is not None:
            self.mask = cv2.resize(np.asarray(mascara, np.uint8), (self.W, self.H), interpolation=cv2.INTER_NEAREST)
        self.modelo = self._recorte(self.cinza_ant, self.caixa)
        self.modelo0 = self.modelo.copy()
        self.pontos = self._cantos(self.cinza_ant)
        self.perdido = 0
        self.angulo = 0.0
        self.escala = 1.0

    # ------------------------------------------------------------------
    def _recorte(self, g, c):
        x, y, w, h = [int(round(v)) for v in c]
        x, y = max(0, x), max(0, y)
        w, h = max(4, min(w, self.W - x)), max(4, min(h, self.H - y))
        return g[y:y + h, x:x + w].copy()

    def _cantos(self, g):
        x, y, w, h = [int(round(v)) for v in self.caixa]
        m = np.zeros_like(g)
        x0, y0 = max(0, x), max(0, y)
        m[y0:max(y0, y + h), x0:max(x0, x + w)] = 255
        if self.mask is not None and self.mask.shape == g.shape:
            m &= (self.mask > 0).astype(np.uint8) * 255
        p = cv2.goodFeaturesToTrack(g, maxCorners=200, qualityLevel=0.01, minDistance=max(3, int(min(w, h) / 25)), mask=m)
        return p if p is not None else np.zeros((0, 1, 2), np.float32)

    def _ncc(self, g, c, escalas=(0.92, 1.0, 1.08), margem=0.6):
        """Procura o modelo perto da caixa prevista. Devolve (caixa, nota)."""
        x, y, w, h = c
        melhor = (None, -1.0)
        for s in escalas:
            mw, mh = max(6, int(self.modelo.shape[1] * s)), max(6, int(self.modelo.shape[0] * s))
            mod = cv2.resize(self.modelo, (mw, mh))
            if margem is None:
                x0, y0, x1, y1 = 0, 0, self.W, self.H
            else:
                mx, my = int(w * margem) + 8, int(h * margem) + 8
                x0, y0 = max(0, int(x) - mx), max(0, int(y) - my)
                x1, y1 = min(self.W, int(x + w) + mx), min(self.H, int(y + h) + my)
            area = g[y0:y1, x0:x1]
            if area.shape[0] < mh or area.shape[1] < mw:
                continue
            r = cv2.matchTemplate(area, mod, cv2.TM_CCOEFF_NORMED)
            _, v, _, loc = cv2.minMaxLoc(r)
            if v > melhor[1]:
                melhor = (np.array([x0 + loc[0], y0 + loc[1], mw, mh], np.float64), float(v))
        return melhor

    def atualizar(self, quadro):
        """Avança um quadro. Devolve dict com caixa (px reais), centro, escala, angulo, confianca, perdido, metodo."""
        im, e = _reduzir(quadro)
        if im.shape[:2] != (self.H, self.W):
            im = cv2.resize(im, (self.W, self.H))
        g = _cinza(im)
        prev = self.caixa.copy()
        prev[:2] += self.vel
        caixa_fluxo, n_inl = None, 0
        if len(self.pontos) >= 6:
            p1, st, _ = cv2.calcOpticalFlowPyrLK(self.cinza_ant, g, self.pontos, None, winSize=(21, 21), maxLevel=3,
                                                 criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
            if p1 is not None:
                bom = st.ravel() == 1
                a, b = self.pontos[bom].reshape(-1, 2), p1[bom].reshape(-1, 2)
                if len(a) >= 6:
                    M, inl = cv2.estimateAffinePartial2D(a, b, method=cv2.RANSAC, ransacReprojThreshold=3.0)
                    if M is not None:
                        n_inl = int(inl.sum())
                        s = math.hypot(M[0, 0], M[1, 0])
                        ang = math.degrees(math.atan2(M[1, 0], M[0, 0]))
                        if 0.7 < s < 1.4 and n_inl >= max(6, 0.3 * len(a)):
                            cx, cy = self.caixa[0] + self.caixa[2] / 2, self.caixa[1] + self.caixa[3] / 2
                            ncx, ncy = M @ np.array([cx, cy, 1.0])
                            nw, nh = self.caixa[2] * s, self.caixa[3] * s
                            caixa_fluxo = np.array([ncx - nw / 2, ncy - nh / 2, nw, nh])
                            self.angulo += ang
                            self.escala *= s
                            self.pontos = b[inl.ravel() == 1].reshape(-1, 1, 2).astype(np.float32)
        caixa_ncc, nota = self._ncc(g, caixa_fluxo if caixa_fluxo is not None else prev)
        metodo, conf = "", 0.0
        if caixa_fluxo is not None and caixa_ncc is not None:
            d = np.linalg.norm((caixa_fluxo[:2] + caixa_fluxo[2:] / 2) - (caixa_ncc[:2] + caixa_ncc[2:] / 2))
            if d < 0.25 * max(caixa_fluxo[2], caixa_fluxo[3]) or nota < 0.5:
                nova, metodo = caixa_fluxo if nota < 0.75 else 0.6 * caixa_fluxo + 0.4 * caixa_ncc, "fluxo+modelo"
                conf = min(1.0, 0.5 * min(1, n_inl / 30) + 0.5 * max(nota, 0))
            elif nota >= 0.8 and n_inl < 20:
                # o modelo está muito seguro e o fluxo tem poucos pontos: fica com o modelo
                nova, metodo, conf = caixa_ncc, "modelo (fluxo fraco discordou)", max(0.0, nota) * 0.8
            else:
                # discordaram e o modelo não está seguro: o fluxo (movimento contínuo, muitos pontos) vale mais.
                # (17/11, estresse: fundo com textura fazia o modelo pular para longe com nota 0,55)
                nova, metodo, conf = caixa_fluxo, "fluxo (modelo discordou)", 0.25 + 0.5 * min(1, n_inl / 30)
        elif caixa_fluxo is not None:
            nova, metodo, conf = caixa_fluxo, "fluxo", 0.5 * min(1, n_inl / 30)
        elif caixa_ncc is not None and nota > 0.45:
            nova, metodo, conf = caixa_ncc, "modelo", nota * 0.8
        else:
            nova, metodo, conf = prev, "previsão", 0.0
        if SEGURAR_NA_OCLUSAO and self.perdido >= 1 and metodo.startswith("fluxo") and nota < 0.55:
            # (25/11) já estava perdido e só o fluxo "acha" o objeto, sem o modelo confirmar: o fluxo costuma estar seguindo
            # o que passou na frente (oclusão) ou o fundo. Fica na previsão pelo movimento até o modelo confirmar.
            nova, metodo, conf = prev, "previsão (fluxo sem confirmação durante a perda)", min(conf, 0.3)
        if conf < 0.35:
            self.perdido += 1
        else:
            self.perdido = 0
        if self.perdido >= 3:
            # busca larga perto da previsão e depois na imagem toda, com o modelo atual e o do primeiro quadro
            limiar = LIMIAR_REENCONTRO
            for margem in (1.5, None):
                achou = False
                for mod in (self.modelo, self.modelo0):
                    guard = self.modelo
                    self.modelo = mod
                    c2, n2 = self._ncc(g, prev, escalas=(0.7, 0.85, 1.0, 1.2, 1.4), margem=margem)
                    self.modelo = guard
                    if c2 is not None and n2 > limiar:
                        nova, metodo, conf, self.perdido = c2, "reencontrado (busca %s)" % ("larga" if margem else "na imagem toda"), n2 * 0.8, 0
                        achou = True
                        break
                if achou:
                    break
        nova = np.array(nova, np.float64)
        nova[2:] = np.clip(nova[2:], 6, [self.W, self.H])
        nova[0] = np.clip(nova[0], -nova[2] * 0.5, self.W - nova[2] * 0.5)
        nova[1] = np.clip(nova[1], -nova[3] * 0.5, self.H - nova[3] * 0.5)
        self.vel = 0.6 * self.vel + 0.4 * ((nova[:2] + nova[2:] / 2) - (self.caixa[:2] + self.caixa[2:] / 2))
        self.caixa = nova
        if conf > 0.6 and self.perdido == 0:
            novo = self._recorte(g, nova)
            if novo.shape[0] >= 6 and novo.shape[1] >= 6:
                self.modelo = cv2.addWeighted(cv2.resize(self.modelo, (novo.shape[1], novo.shape[0])), 0.85, novo, 0.15, 0)
        if len(self.pontos) < 25 or conf < 0.5:
            self.mask = None
            self.pontos = self._cantos(g)
        self.cinza_ant = g
        x, y, w, h = (nova / self.e).tolist()
        return dict(caixa=[round(x, 1), round(y, 1), round(w, 1), round(h, 1)], centro=[round(x + w / 2, 1), round(y + h / 2, 1)],
                    escala=round(self.escala, 4), angulo=round(self.angulo, 2), confianca=round(float(conf), 3),
                    perdido=self.perdido > 0, metodo=metodo, pontos=int(len(self.pontos)))


def rastrear(fonte, caixa=None, ponto=None, passo=1, max_quadros=5000, com_mascara_a_cada=0, ao_progredir=None):
    """Rastreia o objeto no vídeo inteiro. com_mascara_a_cada=N recorta o contorno a cada N quadros (mais lento)."""
    from . import contorno as C
    out = []
    rs = None
    for i, t, q in quadros(fonte, passo, max_quadros):
        if rs is None:
            rs = Rastreador(q, caixa, ponto)
            x, y, w, h = (rs.caixa / rs.e).tolist()
            r = dict(caixa=[x, y, w, h], centro=[x + w / 2, y + h / 2], escala=1.0, angulo=0.0, confianca=1.0, perdido=False, metodo="início")
        else:
            r = rs.atualizar(q)
        r.update(quadro=i, tempo_s=round(t, 3))
        if com_mascara_a_cada and len(out) % int(com_mascara_a_cada) == 0 and not r["perdido"]:
            x, y, w, h = r["caixa"]
            seg = C.segmentar(q, caixa=[x - 0.06 * w, y - 0.06 * h, 1.12 * w, 1.12 * h], auto_caixa=False)
            r["contorno_nos"] = seg["nos"]
            r["area_frac"] = seg["area_frac"]
        out.append(r)
        if ao_progredir and len(out) % 25 == 0:
            ao_progredir(len(out))
    if rs is None:
        raise ValueError("vídeo sem quadros")
    return out


def mapa_calor(fonte, passo=1, max_quadros=900, limiar=18):
    """Mapa de calor do movimento (ideia do OTA): fração do tempo em que cada parte da imagem mudou.
    Devolve (mapa 0..1 no tamanho reduzido, imagem colorida para ver)."""
    ant, soma, n = None, None, 0
    for _, _, q in quadros(fonte, passo, max_quadros):
        g = cv2.cvtColor(_reduzir(q)[0], cv2.COLOR_BGR2GRAY)
        g = cv2.GaussianBlur(g, (5, 5), 0)
        if ant is not None and ant.shape == g.shape:
            d = (cv2.absdiff(g, ant) > limiar).astype(np.float32)
            soma = d if soma is None else soma + d
            n += 1
        ant = g
    if soma is None:
        raise ValueError("vídeo curto demais para mapa de calor (precisa de 2 quadros)")
    m = soma / max(1, n)
    cor = cv2.applyColorMap((np.clip(m * 255 * 2, 0, 255)).astype(np.uint8), cv2.COLORMAP_TURBO)
    return m, cor

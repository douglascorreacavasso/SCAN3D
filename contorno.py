# -*- coding: utf-8 -*-
"""SCAN3D — CONTORNO: separa o objeto do fundo e devolve o contorno em nós + as camadas de cor dentro dele.

Escrito pelo Claude em 17/11/2026 (infraestrutura). Reaproveita o jeito do CIS (separar.py: fundo pela cor da borda em Lab,
contorno por nós com approxPolyDP) e soma o GrabCut do OpenCV para recortar o objeto em foto com fundo de verdade.
Não usa modelo baixado.
"""
import math
import os
import sys

import cv2
import numpy as np

LADO_TRABALHO = 640          # a conta roda numa cópia com no máximo 640 px no lado maior; a máscara volta no tamanho real
CIS = r"C:\Users\Douglas\Downloads\CIS - Clone Imagem Site"


def ler_imagem(caminho_ou_img):
    """Aceita caminho (com acento/espaço), bytes ou array. Devolve BGR uint8 + alfa (ou None)."""
    if isinstance(caminho_ou_img, np.ndarray):
        im = caminho_ou_img
    elif isinstance(caminho_ou_img, (bytes, bytearray)):
        if not caminho_ou_img:
            raise ValueError("imagem vazia (0 bytes)")
        im = cv2.imdecode(np.frombuffer(caminho_ou_img, np.uint8), cv2.IMREAD_UNCHANGED)
    else:
        caminho = str(caminho_ou_img)
        if not os.path.isfile(caminho):
            raise FileNotFoundError("imagem não encontrada: %s" % caminho)
        if os.path.getsize(caminho) == 0:
            raise ValueError("arquivo de imagem vazio (0 bytes)")
        if os.path.getsize(caminho) > 200 * 2 ** 20:
            raise ValueError("imagem com mais de 200 MB")
        im = cv2.imdecode(np.fromfile(caminho, np.uint8), cv2.IMREAD_UNCHANGED)
    if im is None or im.size == 0:
        raise ValueError("não consegui ler a imagem (arquivo quebrado ou formato desconhecido)")
    if im.dtype != np.uint8:
        f = np.nan_to_num(im.astype(np.float32), nan=0.0, posinf=0.0, neginf=0.0)
        im = cv2.normalize(f, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    alfa = None
    if im.ndim == 2:
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
    elif im.shape[2] == 4:
        alfa = im[..., 3].copy()
        im = np.ascontiguousarray(im[..., :3])
    if min(im.shape[:2]) < 8:
        raise ValueError("imagem pequena demais (menos de 8 px)")
    if im.shape[0] * im.shape[1] > 120_000_000:
        raise ValueError("imagem grande demais (mais de 120 megapixels)")
    return im, alfa


def _mascara_fundo_cis(roi, t_cor):
    """Máscara do CIS (separar.mascara, nível 1 = fundo pela cor da borda). Se o CIS não estiver no PC, faz igual aqui."""
    try:
        if CIS not in sys.path and os.path.isdir(CIS):
            sys.path.append(CIS)
        import separar as _S                            # noqa: E402  (programa do doug: CIS)
        return _S.mascara(roi, t_cor, 1).astype(np.uint8), "CIS separar.mascara"
    except Exception:
        lab = cv2.cvtColor(roi, cv2.COLOR_BGR2LAB).astype(np.float32)
        h, w = lab.shape[:2]
        m = max(1, min(h, w) // 40)
        anel = np.concatenate([lab[:m].reshape(-1, 3), lab[-m:].reshape(-1, 3), lab[:, :m].reshape(-1, 3), lab[:, -m:].reshape(-1, 3)])
        d = np.linalg.norm(lab - np.median(anel, 0), axis=2)
        mk = (d > t_cor).astype(np.uint8)
        return cv2.morphologyEx(mk, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)), "cópia local do método do CIS"


def _distancia_fundo(img):
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    h, w = lab.shape[:2]
    m = max(2, min(h, w) // 30)
    anel = np.concatenate([lab[:m].reshape(-1, 3), lab[-m:].reshape(-1, 3), lab[:, :m].reshape(-1, 3), lab[:, -m:].reshape(-1, 3)])
    # fundo pode ter 2-3 cores (parede + mesa): distância até a cor de fundo MAIS PERTO
    k = min(3, max(1, len(anel) // 50))
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    _, _, centros = cv2.kmeans(anel.astype(np.float32), k, None, crit, 2, cv2.KMEANS_PP_CENTERS)
    d = np.min(np.stack([np.linalg.norm(lab - c, axis=2) for c in centros]), axis=0)
    return d, anel


def mapa_destaque(img):
    """Mapa do que chama atenção na foto, sem modelo: resíduo espectral (Hou e Zhang, 2007) × foco (nitidez local)
    × um pouco de preferência pelo meio. Foto de vídeo de robô: o robô está em foco e o fundo desfocado."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    h, w = g.shape
    s = cv2.resize(g, (128, max(16, int(128 * h / w))), interpolation=cv2.INTER_AREA)
    F = np.fft.fft2(s)
    amp = np.log(np.abs(F) + 1e-6)
    fase = np.angle(F)
    res = amp - cv2.blur(amp, (3, 3))
    sal = np.abs(np.fft.ifft2(np.exp(res + 1j * fase))) ** 2
    sal = cv2.GaussianBlur(sal.astype(np.float32), (0, 0), 3)
    sal = cv2.resize(sal / (sal.max() + 1e-9), (w, h))
    lap = np.abs(cv2.Laplacian(cv2.GaussianBlur(g, (3, 3), 0), cv2.CV_32F))
    foco = cv2.GaussianBlur(lap, (0, 0), max(3, w / 40.0))
    foco = foco / (np.percentile(foco, 99) + 1e-6)
    yy, xx = np.mgrid[0:h, 0:w]
    meio = np.exp(-(((xx / w - 0.5) / 0.38) ** 2 + ((yy / h - 0.5) / 0.42) ** 2))
    m = (0.45 * sal + 0.55 * np.clip(foco, 0, 1)) * (0.4 + 0.6 * meio)
    return m / (m.max() + 1e-9)


def caixa_automatica(img):
    """Caixa do objeto principal pelo mapa de destaque (para foto de vídeo com fundo bagunçado)."""
    m = mapa_destaque(img)
    t = max(0.25, float(np.percentile(m, 80)))
    b = (m > t).astype(np.uint8)
    b = cv2.morphologyEx(b, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, st, cen = cv2.connectedComponentsWithStats(b, 8)
    if n <= 1:
        h, w = img.shape[:2]
        return [w // 6, h // 8, 2 * w // 3, 3 * h // 4]
    nota = [st[i, 4] * float(m[lab == i].mean()) for i in range(1, n)]
    i = 1 + int(np.argmax(nota))
    x, y, w, h = st[i, :4]
    H, W = img.shape[:2]
    fx, fy = int(0.08 * w) + 2, int(0.08 * h) + 2
    x0, y0 = max(0, x - fx), max(0, y - fy)
    return [int(x0), int(y0), int(min(W - x0, w + 2 * fx)), int(min(H - y0, h + 2 * fy))]


def segmentar(imagem, caixa=None, ponto=None, iteracoes=5, mascara_previa=None, auto_caixa=True):
    """Igual a _segmentar; se o fundo for bagunçado (confiança baixa) e ninguém deu caixa, tenta de novo com a caixa
    automática do mapa de destaque e fica com a de maior confiança."""
    r = _segmentar(imagem, caixa, ponto, iteracoes, mascara_previa)
    if auto_caixa and caixa is None and mascara_previa is None and r["confianca"] < 0.6:
        img, _ = ler_imagem(imagem)
        cx = caixa_automatica(img)
        r2 = _segmentar(img, cx, ponto, iteracoes, None)
        r2["metodo"] += " + caixa automática (destaque e foco)"
        r2["caixa_automatica"] = cx
        if r2["confianca"] >= r["confianca"] - 0.05:
            return r2
    if SEGUNDA_OPINIAO and caixa is not None and mascara_previa is None:
        # (25/11) com caixa, o GrabCut às vezes come uma parte de cor própria (tela clara). Uma segunda opinião sem caixa
        # (fundo pela borda da foto) vale se o objeto dela cabe na caixa e cobre mais dela, com confiança parecida.
        img, _ = ler_imagem(imagem)
        r2 = _segmentar(img, None, ponto, iteracoes, None)
        m1, m2 = r["mascara"] > 0, r2["mascara"] > 0
        x, y, w, h = [int(round(v)) for v in caixa]
        dentro = np.zeros_like(m2)
        dentro[max(0, y):max(0, y) + max(1, h), max(0, x):max(0, x) + max(1, w)] = True
        if m2.sum() > 0 and (m2 & dentro).sum() >= 0.97 * m2.sum() and (m1 & m2).sum() >= 0.85 * m1.sum()                 and m2.sum() > m1.sum() and r2["confianca"] >= r["confianca"] - 0.1:
            r2["metodo"] += " (segunda opinião sem caixa: cobriu mais do objeto dentro da caixa)"
            return r2
    return r


def _segmentar(imagem, caixa=None, ponto=None, iteracoes=5, mascara_previa=None):
    """Separa o objeto principal.
    caixa = (x, y, w, h) em px da imagem real (opcional; sem caixa usa a imagem toda menos a borda);
    ponto = (x, y) dentro do objeto (opcional: escolhe o pedaço que contém o ponto);
    mascara_previa = máscara do quadro anterior (rastreio) para começar o GrabCut melhor.
    Devolve dict: mascara (uint8 0/1, tamanho real), contorno, nos, caixa, area_frac, confianca, metodo."""
    img, alfa = ler_imagem(imagem)
    H, W = img.shape[:2]
    if alfa is not None and (alfa < 128).mean() > 0.02:
        mk = (alfa >= 128).astype(np.uint8)
        return _resultado(img, mk, "alfa da imagem (PNG transparente)", 1.0, ponto)
    esc = min(1.0, LADO_TRABALHO / float(max(H, W)))
    peq = cv2.resize(img, (max(8, int(W * esc)), max(8, int(H * esc))), interpolation=cv2.INTER_AREA) if esc < 1 else img.copy()
    h, w = peq.shape[:2]
    d, anel = _distancia_fundo(peq)
    ruido = float(np.percentile(np.linalg.norm(anel - np.median(anel, 0), axis=1), 90)) if len(anel) else 4.0
    t_cor = max(6.0, min(40.0, 2.0 * ruido + 6.0))
    m_cis, metodo_cor = _mascara_fundo_cis(peq, t_cor)
    gc = np.full((h, w), cv2.GC_PR_BGD, np.uint8)
    gc[m_cis > 0] = cv2.GC_PR_FGD
    b = max(2, min(h, w) // 60)
    if caixa is not None:
        x, y, cw, ch = [int(round(v * esc)) for v in caixa]
        x, y = max(0, x), max(0, y)
        cw, ch = max(4, min(cw, w - x)), max(4, min(ch, h - y))
        fora = np.ones((h, w), bool)
        fora[y:y + ch, x:x + cw] = False
        # com caixa: dentro começa como "provável objeto" (como o GrabCut clássico), menos o que tem a cor do anel
        # logo FORA da caixa (o fundo de verdade em volta do objeto, não a borda da foto)
        gc[:] = cv2.GC_PR_FGD
        anel = np.zeros((h, w), bool)
        f = max(3, min(h, w) // 25)
        anel[max(0, y - f):y + ch + f, max(0, x - f):x + cw + f] = True
        anel &= fora
        if anel.sum() > 30:
            lab = cv2.cvtColor(peq, cv2.COLOR_BGR2LAB).astype(np.float32)
            amostra = lab[anel]
            k = min(4, max(1, len(amostra) // 80))
            crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
            _, _, cen = cv2.kmeans(amostra, k, None, crit, 2, cv2.KMEANS_PP_CENTERS)
            dd = np.min(np.stack([np.linalg.norm(lab - c, axis=2) for c in cen]), axis=0)
            gc[(dd < 0.6 * t_cor) & ~fora] = cv2.GC_PR_BGD
        gc[fora] = cv2.GC_BGD
    else:
        gc[:b, :] = gc[-b:, :] = cv2.GC_BGD
        gc[:, :b] = gc[:, -b:] = cv2.GC_BGD
    if mascara_previa is not None:
        mp = cv2.resize(np.asarray(mascara_previa, np.uint8), (w, h), interpolation=cv2.INTER_NEAREST)
        nucleo = cv2.erode(mp, np.ones((5, 5), np.uint8), iterations=2) > 0
        gc[(mp > 0) & (gc != cv2.GC_BGD)] = cv2.GC_PR_FGD
        gc[nucleo & (gc != cv2.GC_BGD)] = cv2.GC_FGD
    if ponto is not None:
        px, py = int(ponto[0] * esc), int(ponto[1] * esc)
        if 0 <= px < w and 0 <= py < h:
            cv2.circle(gc, (px, py), max(2, min(h, w) // 50), cv2.GC_FGD, -1)
    metodo = "GrabCut (OpenCV) iniciado pela " + metodo_cor
    if not ((gc == cv2.GC_PR_FGD) | (gc == cv2.GC_FGD)).any():
        gc[h // 3:2 * h // 3, w // 3:2 * w // 3] = cv2.GC_PR_FGD
    try:
        bg, fg = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
        cv2.grabCut(peq, gc, None, bg, fg, int(max(1, min(12, iteracoes))), cv2.GC_INIT_WITH_MASK)
        mk = ((gc == cv2.GC_FGD) | (gc == cv2.GC_PR_FGD)).astype(np.uint8)
    except cv2.error:
        mk = m_cis.copy()
        metodo = metodo_cor + " (GrabCut falhou)"
    mk = _limpar(mk, ponto=None if ponto is None else (ponto[0] * esc, ponto[1] * esc))
    if caixa is not None and FECHAR_DENTES:
        mk = _fechar_dentes(peq, mk, gc == cv2.GC_BGD)
    # confiança: o quanto o objeto se separa do fundo em cor (dentro longe do fundo, fora perto)
    if mk.any() and (~mk.astype(bool)).any():
        dentro = float(np.median(d[mk > 0]))
        fora = float(np.median(d[mk == 0]))
        conf = float(np.clip((dentro - fora) / (dentro + fora + 1e-6), 0, 1))
    else:
        conf = 0.0
    if esc < 1:
        mk = cv2.resize(mk, (W, H), interpolation=cv2.INTER_LINEAR)
        mk = (cv2.GaussianBlur(mk.astype(np.float32), (5, 5), 0) > 0.5).astype(np.uint8)
    return _resultado(img, mk, metodo, conf, ponto)


FECHAR_DENTES = True
SEGUNDA_OPINIAO = False   # 25/11: testada, baixou a média em fundo de textura (98,8 -> 98,0)


def _fechar_dentes(img, mk, fora_caixa):
    """(25/11) "Dente" no contorno: uma parte de cor própria (tela clara, painel) encostada na borda do objeto que o GrabCut
    jogou para o fundo. Entra de volta só se (1) a borda dela encosta no objeto em 60% ou mais e (2) a cor dela é bem
    diferente do fundo de fora da caixa. O vão entre as pernas mostra o fundo, então falha no (2) e continua aberto."""
    if mk.sum() < 50 or fora_caixa.sum() < 50:
        return mk
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    pts = lab[fora_caixa]
    if len(pts) > 20000:
        pts = pts[np.random.default_rng(0).choice(len(pts), 20000, replace=False)]
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    cf = cv2.kmeans(pts, min(8, max(1, len(pts) // 50)), None, crit, 2, cv2.KMEANS_PP_CENTERS)[2]
    d_fun = np.min(np.stack([np.linalg.norm(lab - c, axis=2) for c in cf]), axis=0)
    ref = float(np.median(d_fun[fora_caixa]))
    ys, xs = np.nonzero(mk)
    k = max(5, int(0.15 * max(np.ptp(xs), np.ptp(ys))) | 1)
    fechado = cv2.morphologyEx(mk.astype(np.uint8), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    cand = (fechado > 0) & (mk == 0) & ~fora_caixa
    n, lab_c, st, _ = cv2.connectedComponentsWithStats(cand.astype(np.uint8), 8)
    out = mk.astype(bool).copy()
    viz = cv2.dilate(mk.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    for i in range(1, n):
        if st[i, 4] < 0.002 * mk.sum():
            continue
        comp = (lab_c == i).astype(np.uint8)
        borda = cv2.morphologyEx(comp, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)).astype(bool)
        toque = (borda & viz).sum() / max(1, borda.sum())
        if toque >= 0.6 and float(np.median(d_fun[comp > 0])) > 2.0 * ref + 6:
            out |= comp.astype(bool)
    return out.astype(np.uint8)


def _limpar(mk, ponto=None):
    k = max(3, int(0.01 * max(mk.shape)) | 1)
    mk = cv2.morphologyEx(mk, cv2.MORPH_OPEN, np.ones((k, k), np.uint8))
    mk = cv2.morphologyEx(mk, cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    n, lab, st, cen = cv2.connectedComponentsWithStats(mk, 8)
    if n <= 1:
        return mk
    if ponto is not None:
        px, py = int(np.clip(ponto[0], 0, mk.shape[1] - 1)), int(np.clip(ponto[1], 0, mk.shape[0] - 1))
        alvo = lab[py, px]
        if alvo > 0:
            mk = (lab == alvo).astype(np.uint8)
            return _encher(mk)
    # o maior pedaço, favorecendo o do meio da imagem
    H, W = mk.shape
    nota = [st[i, 4] * (1.0 - 0.5 * math.hypot(cen[i][0] / W - 0.5, cen[i][1] / H - 0.5)) for i in range(1, n)]
    i = 1 + int(np.argmax(nota))
    keep = lab == i
    # pedaços grandes ao lado (braço, orelha separados por sombra) também ficam
    for j in range(1, n):
        if j != i and st[j, 4] > 0.15 * st[i, 4]:
            keep |= lab == j
    return _encher(keep.astype(np.uint8))


def _encher(mk, max_frac=0.015):
    """Fecha só os buracos PEQUENOS (olho escuro, reflexo, tela confundida com fundo). Buraco grande é vão de verdade
    (entre as pernas do EMO, alça, arco do fone) e fica aberto, senão a reconstrução 3D enche o vão."""
    mk = (mk > 0).astype(np.uint8)
    inv = 1 - mk
    n, lab, st, _ = cv2.connectedComponentsWithStats(inv, 4)
    area = max(1, int(mk.sum()))
    H, W = mk.shape
    out = mk.copy()
    for i in range(1, n):
        x, y, w, h, a = st[i]
        toca_borda = x == 0 or y == 0 or x + w >= W or y + h >= H
        if not toca_borda and a <= max_frac * area:
            out[lab == i] = 1
    return out


def contorno_em_nos(mk, max_nos=64, eps_rel=0.004):
    """Contorno de fora em nós (NÃO convexo: mantém reentrâncias como o pescoço e o vão das pernas)."""
    cs, _ = cv2.findContours(mk.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cs:
        return [], []
    c = max(cs, key=cv2.contourArea)
    eps = max(0.5, eps_rel * cv2.arcLength(c, True))
    ap = cv2.approxPolyDP(c, eps, True)
    while len(ap) > max_nos:
        eps *= 1.25
        ap = cv2.approxPolyDP(c, eps, True)
    return c[:, 0, :].tolist(), ap[:, 0, :].tolist()


def camadas_de_cor(img, mk, k_max=6, min_frac=0.02):
    """Camadas dentro do objeto pelas cores (Lab + posição fraca): casca, tela, olhos, detalhes.
    Escolhe o número de grupos pelo ganho de compactação (cotovelo)."""
    sel = mk > 0
    if sel.sum() < 50:
        return []
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
    pts = lab[sel]
    if len(pts) > 40000:
        idx = np.random.default_rng(0).choice(len(pts), 40000, replace=False)
        amostra = pts[idx]
    else:
        amostra = pts
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.5)
    melhores, ant = None, None
    for k in range(1, k_max + 1):
        comp, rot, cen = cv2.kmeans(amostra, k, None, crit, 2, cv2.KMEANS_PP_CENTERS)
        if ant is not None and comp > 0.75 * ant:      # o grupo novo quase não ajudou: para
            break
        melhores, ant = cen, comp
    dist = np.stack([np.linalg.norm(pts - c, axis=1) for c in melhores], 1)
    rot = np.argmin(dist, 1)
    mapa = np.full(mk.shape, -1, np.int32)
    mapa[sel] = rot
    out = []
    total = float(sel.sum())
    for i, c in enumerate(melhores):
        m = (mapa == i).astype(np.uint8)
        frac = m.sum() / total
        if frac < min_frac:
            continue
        bgr = cv2.cvtColor(np.uint8([[np.clip(c, 0, 255)]]), cv2.COLOR_LAB2BGR)[0, 0]
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cs = [x for x in cs if cv2.contourArea(x) > 0.002 * total]
        out.append(dict(indice=i, fracao=round(float(frac), 4), cor_rgb=[int(bgr[2]), int(bgr[1]), int(bgr[0])],
                        claridade=round(float(c[0]) / 2.55, 1), pedacos=len(cs),
                        caixas=[list(map(int, cv2.boundingRect(x))) for x in sorted(cs, key=cv2.contourArea, reverse=True)[:8]]))
    out.sort(key=lambda r: -r["fracao"])
    return out


def _resultado(img, mk, metodo, conf, ponto):
    contorno, nos = contorno_em_nos(mk)
    ys, xs = np.nonzero(mk)
    caixa = [int(xs.min()), int(ys.min()), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)] if len(xs) else [0, 0, 0, 0]
    return dict(mascara=mk.astype(np.uint8), contorno=contorno, nos=nos, caixa=caixa,
                area_frac=round(float(mk.mean()), 4), confianca=round(float(conf), 3), metodo=metodo,
                camadas=camadas_de_cor(img, mk), tamanho=[int(img.shape[1]), int(img.shape[0])])


def iou(a, b):
    a, b = np.asarray(a) > 0, np.asarray(b) > 0
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 1.0


def desenhar(img, res, caminho=None):
    """Imagem de conferência: contorno verde, nós amarelos, caixa azul e camadas em cor."""
    im, _ = ler_imagem(img)
    out = im.copy()
    if res.get("contorno"):
        cv2.polylines(out, [np.int32(res["contorno"])], True, (60, 200, 90), max(1, im.shape[1] // 400))
    for p in res.get("nos", []):
        cv2.circle(out, tuple(map(int, p)), max(2, im.shape[1] // 250), (40, 210, 240), -1)
    x, y, w, h = res.get("caixa", [0, 0, 0, 0])
    cv2.rectangle(out, (x, y), (x + w, y + h), (230, 160, 60), 1)
    if caminho:
        cv2.imencode(".png", out)[1].tofile(caminho)
    return out

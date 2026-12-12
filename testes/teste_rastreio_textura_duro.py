import sys, os, math, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scan3d import gabaritos as G, render as R, rastreio as RA
if len(sys.argv) > 2:
    RA.SUAVIZAR_CINZA, RA.SEGURAR_NA_OCLUSAO = sys.argv[2] == '1', sys.argv[3] == '1'
    RA.LIMIAR_REENCONTRO = float(sys.argv[4])
def caso(nome, semente, ruido, ocl):
    rng = np.random.default_rng(semente)
    pecas = G.robo(nome); yaw = float(rng.uniform(-40, 40))
    obj = R.imagem(pecas, yaw, 12, 160, contorno=False); msk = R.silhueta(pecas, yaw, 12, 160)
    f0 = rng.integers(0, 255, (360 // 16 + 1, 640 // 16 + 1, 3), dtype=np.uint8)
    fnd = cv2.GaussianBlur(cv2.resize(f0, (640, 360), interpolation=cv2.INTER_CUBIC), (0, 0), 2)
    frs, gt = [], []
    k = semente
    for i in range(60):
        cx = 320 + 200 * math.sin(i / 14 + k); cy = 180 + 80 * math.sin(i / 9 + k)
        s = 0.8 + 0.25 * math.sin(i / 20); a = 12 * math.sin(i / 11)
        Mt = cv2.getRotationMatrix2D((80, 80), a, s); Mt[0, 2] += cx - 80; Mt[1, 2] += cy - 80
        o = cv2.warpAffine(obj, Mt, (640, 360)); m = cv2.warpAffine(msk, Mt, (640, 360), flags=cv2.INTER_NEAREST)
        f = fnd.copy(); f[m > 0] = o[m > 0]
        if ruido == 1:
            f = np.clip(f + rng.normal(0, 10, f.shape), 0, 255).astype(np.uint8)
        elif ruido == 2:
            f = cv2.convertScaleAbs(cv2.GaussianBlur(f, (5, 5), 0), alpha=0.8 + 0.4 * math.sin(i / 7), beta=0)
        if ocl and 25 <= i < 31:
            f[120:260, int(cx) - 40:int(cx) + 60] = (30, 30, 30)
        ys, xs = np.nonzero(m)
        frs.append(f); gt.append(((xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2, ys.max() - ys.min(), xs.min(), ys.min(), xs.max() - xs.min()))
    g = gt[0]
    tr = RA.rastrear(frs, caixa=[g[3], g[4], g[5], g[2]])
    err = [math.hypot(r['centro'][0] - q[0], r['centro'][1] - q[1]) / q[2] for r, q in zip(tr, gt)]
    primeiro = next((i for i, e in enumerate(err) if e > 0.3), None)
    return np.mean(err), max(err), primeiro, (tr[primeiro]['metodo'] if primeiro is not None else '')
res = []
for nome in ('emo_like', 'bmo_like', 'walle_like', 'loona_like', 'eilik_like'):
    for sem in range(4):
        for ruido, ocl in ((1, True), (2, False)):
            m, mx, p, met = caso(nome, sem, ruido, ocl)
            res.append(m < 0.10 and mx < 0.5)
            if not res[-1]:
                print('FALHA', nome, sem, 'ruido', ruido, 'ocl', ocl, 'médio %.2f máx %.2f; perdeu no quadro %s (%s)' % (m, mx, p, met), flush=True)
print(sys.argv[1] if len(sys.argv) > 1 else '', 'passaram %d de %d' % (sum(res), len(res)))

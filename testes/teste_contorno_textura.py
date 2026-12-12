import sys, os, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scan3d import gabaritos as G, render as R, contorno as C
rng = np.random.default_rng(3)
def fundo(h, w):
    f = rng.integers(0, 255, (h // 16 + 1, w // 16 + 1, 3), dtype=np.uint8)
    return cv2.GaussianBlur(cv2.resize(f, (w, h), interpolation=cv2.INTER_CUBIC), (0, 0), 2)
casos = []
for nome in ['bmo_like', 'walle_like', 'emo_like', 'eilik_like', 'loona_like']:
    for k in range(4):
        pecas = G.robo(nome); y = float(rng.uniform(-60, 60)); p = float(rng.uniform(0, 30))
        obj = R.imagem(pecas, y, p, 260, contorno=False); msk = R.silhueta(pecas, y, p, 260)
        img = fundo(400, 400); x0, y0 = int(rng.integers(20, 120)), int(rng.integers(20, 120))
        sub = msk > 0; img[y0:y0+260, x0:x0+260][sub] = obj[sub]
        ver = np.zeros((400, 400), np.uint8); ver[y0:y0+260, x0:x0+260] = sub
        ys, xs = np.nonzero(ver)
        casos.append((nome, img, ver, [xs.min()-12, ys.min()-12, xs.max()-xs.min()+24, ys.max()-ys.min()+24]))
def medir(rotulo):
    r = [C.iou(C.segmentar(img, caixa=cx)['mascara'], ver) for _, img, ver, cx in casos]
    print(rotulo, 'média %.3f, mínimo %.3f, abaixo de 0,9: %d de %d' % (np.mean(r), min(r), sum(x < 0.9 for x in r), len(r)),
          [(casos[i][0], round(x, 3)) for i, x in enumerate(r) if x < 0.95], flush=True)
medir(sys.argv[1] if len(sys.argv) > 1 else 'atual')

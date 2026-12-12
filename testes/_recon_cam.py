import json, sys, os, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scan3d import render as R, reconstrucao as RC, ficha as F
fi = json.load(open(os.path.join(os.path.dirname(__file__), 'fichas', 'emo_teste.json'), encoding='utf-8'))
ver = [p['malha'] for p in F.construir_pecas(fi, 96)]
V = np.concatenate([m.v for m in ver]); alt = float(np.ptp(V[:, 1])); c = V.mean(0)
def vista(y, p, lado=512):
    uvz = R.projetar(V, y, p); mn, mx = uvz[:, :2].min(0), uvz[:, :2].max(0); s = 0.84 * lado / (mx - mn).max(); off = lado / 2 - s * (mn + mx) / 2
    v = RC.Vista(R.silhueta(ver, y, p, lado), R.imagem(ver, y, p, lado, contorno=False), y, p, nome='y%d' % y)
    v.s, v.cu, v.cv, v.camera_conhecida = s, off[0], off[1], True
    return v
for ys in ([0, 90], [0, 35, 90], [0, 45, 90, 135, 180]):
    vs = [vista(y, 12) for y in ys]
    m, rel = RC.reconstruir(vs, altura_mm=alt, res=int(sys.argv[2]) if len(sys.argv)>2 else 96, ajustar=False, simetria=sys.argv[1]=="1")
    novas = [R.fidelidade(m, R.silhueta(ver, y, p, 512), y, p, buscar_angulo=0)[0]['nota_pct'] for y, p in [(60, 25), (135, 10), (-20, 40), (200, 5)]]
    print('V.mean', np.round(c,2)) if ys==[0,90] else None; print('CAMERA CERTA', ys, 'conf', [c['iou_pct'] for c in rel['conferencia']], 'novas', novas, 'tam', rel['malha']['tamanho_mm'])

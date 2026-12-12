# -*- coding: utf-8 -*-
"""Teste rápido da reconstrução com gabarito (modelo conhecido -> fotos sintéticas -> reconstrução -> vistas novas)."""
import json, sys, time, os
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scan3d import render as R, reconstrucao as RC, ficha as F
fi = json.load(open(os.path.join(os.path.dirname(__file__), 'fichas', 'emo_teste.json'), encoding='utf-8'))
pecas = F.construir_pecas(fi, 96)
ver = [p['malha'] for p in pecas]
V = np.concatenate([m.v for m in ver]); alt = float(np.ptp(V[:, 1]))
print('real', np.round(np.ptp(V, 0), 1))
def teste(yaws, pitch=12):
    vs = [RC.Vista(R.silhueta(ver, y, pitch, 512), R.imagem(ver, y, pitch, 512, contorno=False), y, pitch, nome='y%d' % y) for y in yaws]
    t = time.time(); m, rel = RC.reconstruir(vs, altura_mm=alt, res=96)
    novas = [R.fidelidade(m, R.silhueta(ver, y, p, 512), y, p, buscar_angulo=0)[0]['nota_pct'] for y, p in [(60, 25), (135, 10), (-20, 40), (200, 5)]]
    print(yaws, 'conf', [c['iou_pct'] for c in rel['conferencia']], 'novas', novas, 'tam', rel['malha']['tamanho_mm'], 'cor%', rel.get('cor_cobertura_pct'), round(time.time() - t, 1), 's')
    return m
for ys in ([30], [0, 90], [0, 35, 90], [0, 45, 90, 135, 180]):
    m = teste(ys)
cv2.imwrite(os.path.join(os.path.dirname(__file__), '..', 'SAIDA', '_teste', 'recon5.png'), np.hstack([R.imagem(m, 30, 15, 400), R.imagem(ver, 30, 15, 400)]))

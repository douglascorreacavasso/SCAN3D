import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scan3d import gabaritos as G, render as R, reconstrucao as RC
for nome in ("bmo_like", "emo_like", "eilik_like"):
    pecas = G.robo(nome); V = np.concatenate([m.v for m in pecas]); tam = G.tamanho(pecas)
    for foco_rel in (1.5, 2.5):                       # câmera perto (1,5x o tamanho do robô) e média
        vistas = [(0, 12), (45, 15), (90, 10)]
        res = {}
        for usar in (False, True):
            vs = []
            for y, p in vistas:
                uvz = R.projetar(V, y, p, 0, foco_rel); mn, mx = uvz[:, :2].min(0), uvz[:, :2].max(0)
                k = 0.84 * 320 / (mx - mn).max(); D = foco_rel * float(np.ptp(V, axis=0).max())
                vs.append(RC.Vista(R.silhueta(pecas, y, p, 320, foco_rel=foco_rel), None, y, p, nome="y%d" % y, foco_px=k * D if usar else None))
            m, rel = RC.reconstruir(vs, altura_mm=float(tam[1]), res=96, cores=False)
            novas = [R.fidelidade(m, R.silhueta(pecas, y, p, 320), y, p, buscar_angulo=0)[0]["nota_pct"] for y, p in [(60, 25), (135, 10), (-20, 40)]]
            ed = np.abs(np.ptp(m.v, axis=0) - tam) / tam
            res[usar] = (round(float(np.mean(novas)), 1), np.round(100 * ed).tolist())
        print(nome, "câmera a %.1fx" % foco_rel, "sem perspectiva", res[False], "| com perspectiva", res[True], flush=True)

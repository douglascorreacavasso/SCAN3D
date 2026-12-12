# -*- coding: utf-8 -*-
"""SCAN3D / Impressora 3D — FATIADOR próprio (camadas, paredes, preenchimento, suportes, saia/aba, G-code) + arquivo 3MF.

Escrito pelo Claude em 01/12/2026 (infraestrutura). Ideias e nomes dos ajustes seguem os fatiadores abertos (PrusaSlicer,
Cura, OrcaSlicer: todos AGPL/LGPL, usados só como referência de comportamento; nenhum código copiado). Usa shapely/pyclipper
(já no .venv) para os polígonos. É um fatiador BÁSICO e honesto: paredes, topo/base sólidos, 6 padrões de preenchimento,
suporte em grade por ângulo de saliência, saia e aba. Não faz: ponte otimizada, costura escondida, aceleração/pressão,
árvore de suporte orgânica, várias cores.

Coordenadas de entrada: as do SCAN3D (mm, Y para cima). Na mesa: X e Y da mesa, Z = altura (Z da impressora = Y do SCAN3D).
"""
import base64
import io
import json
import math
import time
import zipfile

import numpy as np
from shapely import affinity
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Polygon
import shapely
import shapely.prepared
from shapely.ops import linemerge, polygonize, unary_union

PADRAO = dict(altura_camada=0.2, primeira_camada=0.24, largura_linha=0.42, paredes=2, camadas_topo=4, camadas_base=3,
              preenchimento=15, padrao="giroide", suporte=False, angulo_suporte=50, densidade_suporte=15, folga_suporte=0.2,
              saia=True, aba=0.0, temp_bico=210, temp_mesa=60, vel_parede=40, vel_preenchimento=60, vel_viagem=150,
              filamento=1.75, densidade_material=1.24, mesa=[220, 220, 250],
              # 06/12: retração e salto em Z (sem isso a impressora real escorre fio nas viagens), velocidades da 1ª camada e
              # da parede de fora, ventoinha, começo com purga e perfil da impressora
              retracao=0.0, vel_retracao=35, viagem_min_retracao=2.0, salto_z=0.0, vel_externa=0, vel_primeira=0,
              temp_bico_primeira=0, temp_bico_espera=0, ventoinha_desde=1, purga=False, perfil="",
              # 06/12 noite: linha de largura variável nos vãos que as paredes não cobrem (parede fina, fresta entre paredes)
              preencher_vaos=True,
              # 06/12 noite: costura = onde cada volta de parede começa e termina. "atras": todas no ponto mais ao fundo (Y maior),
              # a marquinha vira uma linha reta escondida atrás; "solta": onde o contorno começar (antes era sempre assim)
              costura="atras",
              # 07/12: PONTES (miolo sólido sobre o vazio): direção escolhida para as linhas caírem nas duas pontas em cima
              # de apoio, fio redondo e mais grosso (fluxo 0,95 do bico), mais devagar. bico = diâmetro do bico (mm)
              pontes=True, vel_ponte=25, fluxo_ponte=0.95, bico=0.4,
              # 07/12: programa Impressora 3D (estilo PrusaSlicer): as peças ficam onde a pessoa pôs na mesa (coordenadas já
              # em mm da mesa, Z para cima no visor = Y do SCAN3D); False = centraliza tudo como antes. vel_topo = topo sólido
              manter_posicao=False, vel_topo=0,
              # ventoinha em % (PLA 100, PETG 50, ABS 0) e compensação do "pé de elefante" (1ª camada encolhe X mm na borda)
              ventoinha=100, pe_elefante=0.0,
              # 07/12: "Suportes somente na mesa de impressão" (PrusaSlicer): coluna de suporte que encostaria na peça some
              suporte_so_mesa=False,
              # 07/12 tarde (calibração guiada do doug): altura do bico somada a todo Z (mm; negativo = mais perto da mesa),
              # fluxo geral e da 1ª camada (%), e "força para sair material": filamento empurrado parado antes da purga (mm)
              ajuste_z=0.0, fluxo=100, fluxo_primeira=100, purga_extra=0.0,
              # 07/12 tarde: preenchimento mais forte perto da parede (faixa em mm e densidade dela) e faixas de altura com
              # preenchimento próprio: [{"z_de": 0, "z_ate": 5, "preenchimento": 100, "padrao": "linhas"}, ...]
              reforco_borda_mm=0.0, reforco_borda=0, faixas=None)
# 06/12: a impressora do doug (achada em D:\PROGRAMAS\MY_AI\08_HARDWARE_MAQUINAS_E_INTEGRACOES\TwoTrees BLU-3 V2): números do perfil
# do PrusaSlicer que já foi testado lá (0.20mm QUALITY + Generic PLA). Só números de máquina, nenhum código copiado.
_BLU3 = dict(mesa=[235, 235, 280], altura_camada=0.2, primeira_camada=0.2, largura_linha=0.45, paredes=3, camadas_topo=5, camadas_base=4,
             preenchimento=15, padrao="grade", temp_bico=205, temp_bico_primeira=205, temp_bico_espera=150, temp_mesa=60,
             vel_parede=40, vel_externa=25, vel_preenchimento=50, vel_primeira=20, vel_viagem=150, filamento=1.75,
             viagem_min_retracao=2.0, salto_z=0.2, ventoinha_desde=1, purga=True, saia=True)
PERFIS = {
    "blu3_direct": dict(_BLU3, nome="TwoTrees BLU-3 V2 i3 · Direct Drive (bico 0,4)", retracao=1.5, vel_retracao=35),
    "blu3_bowden": dict(_BLU3, nome="TwoTrees BLU-3 V2 i3 · Bowden (bico 0,4)", retracao=5.0, vel_retracao=40),
    "generica": dict(nome="Outra impressora (genérica)"),
}
PADROES = ("linhas", "grade", "triangulos", "giroide", "concentrico", "colmeia", "cubico")
CAMADAS_MAX = 4000
LIMITES = dict(altura_camada=(0.04, 1.0), primeira_camada=(0.05, 1.0), largura_linha=(0.1, 2.0), paredes=(0, 20), camadas_topo=(0, 50),
               camadas_base=(0, 50), preenchimento=(0, 100), angulo_suporte=(0, 89), densidade_suporte=(1, 100), folga_suporte=(0, 5),
               aba=(0, 50), temp_bico=(0, 450), temp_mesa=(0, 150), vel_parede=(1, 1000), vel_preenchimento=(1, 1000),
               vel_viagem=(1, 2000), filamento=(1.0, 3.0), densidade_material=(0.5, 20), retracao=(0, 15), vel_retracao=(1, 200),
               viagem_min_retracao=(0, 50), salto_z=(0, 5), vel_ponte=(1, 1000), vel_topo=(0, 1000), ventoinha=(0, 100), pe_elefante=(0, 2), fluxo_ponte=(0.3, 2.0), bico=(0.1, 2.0), vel_externa=(0, 1000), vel_primeira=(0, 1000), temp_bico_primeira=(0, 450),
               temp_bico_espera=(0, 450), ventoinha_desde=(0, 50), ajuste_z=(-3, 3), fluxo=(50, 150), fluxo_primeira=(50, 200),
               purga_extra=(0, 60), reforco_borda_mm=(0, 30), reforco_borda=(0, 100))


def _tri_de_visor(pecas):
    """[{posicoes b64 float32, indices b64 uint32}] -> V (n,3), F (m,3) juntos."""
    Vs, Fs, base = [], [], 0
    for p in pecas:
        v = np.frombuffer(base64.b64decode(p["posicoes"]), "<f4").reshape(-1, 3).astype(np.float64)
        f = np.frombuffer(base64.b64decode(p["indices"]), "<u4").reshape(-1, 3).astype(np.int64) + base
        Vs.append(v)
        Fs.append(f)
        base += len(v)
    if not Vs:
        raise ValueError("nada para fatiar")
    return np.concatenate(Vs), np.concatenate(Fs)


def na_mesa(V, mesa):
    """Põe a peça em pé na mesa (Z da impressora = Y do SCAN3D), centralizada. Devolve pontos (x, y, z) da impressora."""
    P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)
    P[:, 2] -= P[:, 2].min()
    c = (P[:, :2].min(0) + P[:, :2].max(0)) / 2
    P[:, 0] += mesa[0] / 2 - c[0]
    P[:, 1] += mesa[1] / 2 - c[1]
    return P


def corte_na_altura(P, F, z):
    """Polígonos (shapely) da fatia na altura z (regra par/ímpar: buraco dentro de buraco volta a ser cheio)."""
    T = P[F]
    zs = T[:, :, 2]
    # 06/12 (teste de inversão): corte EXATAMENTE na altura de um vértice (face reta de uma peça de CAD) podia dar fatia
    # vazia; sobe um fio de cabelo (0,1 µm) para o corte sempre atravessar as faces
    while np.any(np.abs(zs - z) < 1e-5):
        z += 1e-4
    cruza = (zs.min(1) < z) & (zs.max(1) > z)
    T = T[cruza]
    if not len(T):
        return Polygon()
    segs = []
    for tri in T:
        pts = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            za, zb = tri[a, 2], tri[b, 2]
            if (za < z) != (zb < z):
                t = (z - za) / (zb - za)
                pts.append(tuple((tri[a, :2] + t * (tri[b, :2] - tri[a, :2])).round(4)))
        if len(pts) == 2 and pts[0] != pts[1]:
            segs.append(LineString(pts))
    # 06/12 (teste de inversão): o polygonize devolve o anel JÁ com o furo e o furo de novo como peça; no par/ímpar isso
    # tapava o furo (anel, argola, peça vazada saíam maciços). Só o contorno de fora de cada face entra no par/ímpar.
    polys = [Polygon(p.exterior) for p in polygonize(unary_union(segs))]
    if not polys:
        return Polygon()
    polys.sort(key=lambda p: -p.area)
    res = Polygon()
    for p in polys:
        res = res.symmetric_difference(p)
    return res.buffer(0)


def _linhas(regiao, angulo, espaco, desloc=0.0, ordenar=True):
    if regiao.is_empty or espaco <= 0:
        return []
    c = regiao.centroid
    r = math.hypot(*(np.array(regiao.bounds[2:]) - np.array(regiao.bounds[:2]))) / 2 + espaco
    n = int(2 * r / espaco) + 2
    if n > 20000:
        raise ValueError("preenchimento denso demais para esta peça")
    ls = [((c.x - r, c.y - r + k * espaco + desloc), (c.x + r, c.y - r + k * espaco + desloc)) for k in range(n)]
    ml = affinity.rotate(MultiLineString(ls), angulo, origin=c)
    cams = _caminhos(ml.intersection(regiao))
    return _ordenar(cams, regiao, espaco) if ordenar else cams


def _ordenar(cams, regiao, espaco, juntar=None):
    """07/12: ordem das linhas como nos fatiadores de mercado: cada linha começa na ponta mais perto de onde a anterior
    acabou (vai e volta, sem atravessar a peça de volta a cada linha) e, no preenchimento sólido (linhas encostadas),
    a ponta de uma liga na próxima por dentro da peça, virando um caminho só. Antes todas iam no mesmo sentido:
    cada linha terminava com uma viagem longa, retração e salto do bico."""
    if len(cams) < 2:
        return cams
    juntar = espaco < 1.0 if juntar is None else juntar
    dentro = shapely.prepared.prep(regiao.buffer(0.01)) if juntar else None
    ini = np.array([c[0] for c in cams], float)
    fim = np.array([c[-1] for c in cams], float)
    livre = np.ones(len(cams), bool)
    k = int(np.argmin(ini[:, 0] + ini[:, 1]))
    livre[k] = False
    atual = list(cams[k])
    saida = []
    for _ in range(len(cams) - 1):
        p = np.array(atual[-1])
        di = np.where(livre, np.hypot(*(ini - p).T), np.inf)
        df = np.where(livre, np.hypot(*(fim - p).T), np.inf)
        i, j = int(np.argmin(di)), int(np.argmin(df))
        if df[j] < di[i]:
            prox, d = list(cams[j])[::-1], df[j]
            livre[j] = False
        else:
            prox, d = list(cams[i]), di[i]
            livre[i] = False
        if juntar and d <= 2.0 * espaco and dentro.contains(LineString([atual[-1], prox[0]])):
            atual += prox
        else:
            saida.append(atual)
            atual = prox
    saida.append(atual)
    return saida


def _giroide(regiao, z, espaco):
    if regiao.is_empty:
        return []
    x0, y0, x1, y1 = regiao.bounds
    per = 2 * espaco * 2
    fase = 2 * math.pi * z / per
    xs = np.arange(x0 - espaco, x1 + espaco, max(0.2, espaco / 6))
    ls = []
    vertical = int(z / 0.6) % 2 == 0
    for k in range(int((y1 - y0) / espaco) + 3):
        base = y0 - espaco + k * espaco
        ys = base + 0.35 * espaco * np.sin(2 * math.pi * xs / per + fase + k * math.pi)
        ls.append(list(zip(xs, ys)))
    ml = MultiLineString(ls)
    if vertical:
        ml = affinity.rotate(ml, 90, origin=regiao.centroid)
    return _caminhos(ml.intersection(regiao))


def _concentrico(regiao, espaco, largura):
    out, k = [], 0
    while k < 400:
        r = regiao.buffer(-(k + 0.5) * espaco)
        if r.is_empty:
            break
        out += _aneis(r)
        k += 1
    return out


def _aneis(g):
    out = []
    for p in getattr(g, "geoms", [g]):
        if p.is_empty or not hasattr(p, "exterior"):
            continue
        out.append(list(p.exterior.coords))
        out += [list(i.coords) for i in p.interiors]
    return out


def _vaos(reg, cobertos, s, w, h):
    """PREENCHER VÃOS (o "gap fill" dos fatiadores de mercado). O que as paredes não cobrem e não é miolo (parede mais fina
    que uma linha, fresta entre paredes em canto ou estreitamento) ganha UMA linha pelo meio do vão, com a largura do vão
    naquele ponto. O meio do vão sai do diagrama de Voronoi dos pontos da borda (eixo medial). Cada ponto do caminho
    leva a largura como 3º número: (x, y, largura). Achado pelo teste de inversão (casca coberta 81% na peça de paredes
    finas contra 95% do PrusaSlicer)."""
    vaos = reg.difference(cobertos)
    if vaos.is_empty:
        return []
    abre = 0.2 * s                                     # fresta com menos de 0,4 linha de largura não vale uma linha
    vaos = vaos.buffer(-abre, join_style=2).buffer(abre, join_style=2)
    out = []
    for g in getattr(vaos, "geoms", [vaos]):
        if g.is_empty or g.geom_type != "Polygon" or g.area < (0.5 * s) ** 2:
            continue
        borda = g.boundary.segmentize(0.2)      # 0,12 dava o mesmo resultado (93,8 x 94,2% / 97,1 x 96,9%) e 4x mais lento
        pts = shapely.get_coordinates(borda)
        if len(pts) < 4 or len(pts) > 20000:
            continue
        # células de Voronoi (10x mais rápido que pedir só as arestas ao GEOS); as arestas saem dos contornos das células
        cel = shapely.get_parts(shapely.voronoi_polygons(shapely.MultiPoint(pts)))
        xy, qual = shapely.get_coordinates(shapely.get_exterior_ring(cel), return_index=True)
        mesma = qual[:-1] == qual[1:]
        A, B = xy[:-1][mesma], xy[1:][mesma]
        chave = np.round(np.where((A[:, :1] < B[:, :1]) | ((A[:, :1] == B[:, :1]) & (A[:, 1:] < B[:, 1:])),
                                  np.c_[A, B], np.c_[B, A]), 6)
        _, uni = np.unique(chave, axis=0, return_index=True)            # cada aresta aparece em duas células
        A, B = A[uni], B[uni]
        M = (A + B) / 2
        shapely.prepare(g)
        ok = shapely.contains_xy(g, A[:, 0], A[:, 1]) & shapely.contains_xy(g, B[:, 0], B[:, 1]) & shapely.contains_xy(g, M[:, 0], M[:, 1])
        A, B = A[ok], B[ok]
        if not len(A):
            continue
        b = g.boundary
        ini, fim = shapely.distance(b, shapely.points(A)), shapely.distance(b, shapely.points(B))
        dmax = float(max(ini.max(), fim.max()))
        sel = (ini >= 0.35 * dmax) & (fim >= 0.35 * dmax)                # corta os galhos que vão aos cantos
        if not sel.any():
            continue
        juntas = linemerge(shapely.multilinestrings(shapely.linestrings(np.stack([A[sel], B[sel]], axis=1))))
        for ln in getattr(juntas, "geoms", [juntas]):
            if ln.is_empty or ln.length < 0.5 * s:
                continue
            xy = shapely.get_coordinates(ln.simplify(0.02))
            larg = np.clip(2.0 * shapely.distance(b, shapely.points(xy)), 0.5 * s, 2.0 * w)
            out.append([(float(x), float(y), float(l)) for (x, y), l in zip(xy, larg)])
    return out


def _costura(anel, modo, alvo):
    """Gira o anel fechado para começar no ponto mais perto do alvo (atrás e ao centro da peça)."""
    if modo != "atras" or len(anel) < 4:
        return anel
    pts = anel[:-1] if anel[0] == anel[-1] else anel
    k = min(range(len(pts)), key=lambda i: (pts[i][0] - alvo[0]) ** 2 + (pts[i][1] - alvo[1]) ** 2)
    novo = list(pts[k:]) + list(pts[:k])
    return novo + [novo[0]]


def _ponte(regiao_ponte, apoio, s, passo):
    """Escolhe a direção das linhas da ponte: a que deixa mais comprimento com as DUAS pontas em cima de apoio (camada de
    baixo); empate: linhas mais curtas no ar. Devolve a lista de caminhos."""
    ancora = apoio.buffer(0.5)
    shapely.prepare(ancora)
    melhor, chave_m = [], None
    for ang in range(0, 180, 15):
        cams = _linhas(regiao_ponte, ang, passo, ordenar=False)
        if not cams:
            continue
        ok = tot = 0.0
        for c in cams:
            L = math.hypot(c[-1][0] - c[0][0], c[-1][1] - c[0][1])
            tot += L
            if shapely.contains_xy(ancora, c[0][0], c[0][1]) and shapely.contains_xy(ancora, c[-1][0], c[-1][1]):
                ok += L
        chave = (ok / max(tot, 1e-9), -tot / len(cams))
        if chave_m is None or chave > chave_m:
            melhor, chave_m = cams, chave
    return _ordenar(melhor, regiao_ponte, passo, juntar=False)   # vai e volta, cada linha da ponte inteira e separada


def _caminhos(g):
    if g.is_empty:
        return []
    if g.geom_type == "LineString":
        return [list(g.coords)]
    return [list(x.coords) for x in getattr(g, "geoms", []) if x.geom_type == "LineString" and not x.is_empty]


def preenchimento(regiao, padrao, densidade, k, z, largura):
    if densidade <= 0 or regiao.is_empty:
        return []
    esp = largura * 100.0 / max(1.0, min(100.0, densidade))
    if densidade >= 99.5:                  # 07/12: preenchimento TOTAL = linhas encostadas, cruzando a cada camada (peça maciça)
        return _linhas(regiao, 45 if k % 2 else -45, largura)
    if padrao == "cubico":                 # 07/12: 3 direções que andam com a altura: formam cubinhos em pé (forte em todo sentido)
        d = esp * 3
        return (_linhas(regiao, 0, d, desloc=(z * 0.7071) % d) + _linhas(regiao, 60, d, desloc=(z * 0.7071) % d)
                + _linhas(regiao, 120, d, desloc=(-z * 0.7071) % d))
    if padrao == "linhas":
        return _linhas(regiao, 45 if k % 2 else -45, esp)
    if padrao == "grade":
        return _linhas(regiao, 45, esp * 2) + _linhas(regiao, -45, esp * 2)
    if padrao == "triangulos":
        return _linhas(regiao, 0, esp * 3) + _linhas(regiao, 60, esp * 3) + _linhas(regiao, 120, esp * 3)
    if padrao == "colmeia":
        return _linhas(regiao, (k % 3) * 60, esp * 1.5)
    if padrao == "concentrico":
        return _concentrico(regiao, esp, largura)
    return _giroide(regiao, z, esp)


def fatiar(pecas, ajustes=None, ao_progredir=None):
    a = dict(PADRAO)
    perfil = str((ajustes or {}).get("perfil") or "")
    if perfil and perfil not in PERFIS:
        raise ValueError("impressora desconhecida: %s" % perfil[:40])
    if perfil:                                                # números da impressora; o que a pessoa mudar na tela vale por cima
        a.update({k: v for k, v in PERFIS[perfil].items() if k in PADRAO})
    a.update({k: v for k, v in (ajustes or {}).items() if k in PADRAO})
    a["perfil"] = perfil
    if a["costura"] not in ("atras", "solta"):
        raise ValueError("costura: 'atras' ou 'solta'")
    if a["padrao"] not in PADROES:
        raise ValueError("padrão de preenchimento desconhecido: %s" % a["padrao"])
    faixas = []
    if a.get("faixas"):
        if not isinstance(a["faixas"], list) or len(a["faixas"]) > 20:
            raise ValueError("faixas: lista de até 20 faixas de altura")
        for f in a["faixas"]:
            if not isinstance(f, dict):
                raise ValueError("faixas: cada faixa é {z_de, z_ate, preenchimento, padrao}")
            try:
                z0, z1, dens = float(f.get("z_de", 0)), float(f.get("z_ate", 0)), float(f.get("preenchimento", 0))
            except (TypeError, ValueError):
                raise ValueError("faixas: números inválidos")
            pd = f.get("padrao") or a["padrao"]
            if not (0 <= z0 < z1 <= 5000) or not (0 <= dens <= 100) or pd not in PADROES:
                raise ValueError("faixas: altura, densidade (0 a 100) ou padrão fora do possível")
            faixas.append((z0, z1, dens, pd))
    a["faixas"] = [dict(z_de=f[0], z_ate=f[1], preenchimento=f[2], padrao=f[3]) for f in faixas]
    for k, (lo, hi) in LIMITES.items():                       # bateria de ataques 01/12: número fora do possível
        try:
            v = float(a[k])
        except (TypeError, ValueError):
            raise ValueError("%s precisa ser um número" % k)
        if not (lo <= v <= hi):
            raise ValueError("%s fora do possível (%g a %g)" % (k, lo, hi))
    try:
        a["mesa"] = [float(x) for x in a["mesa"]][:3]
    except (TypeError, ValueError):
        raise ValueError("mesa: três números (X, Y e altura em mm)")
    if len(a["mesa"]) != 3 or not all(10 <= x <= 2000 for x in a["mesa"]):
        raise ValueError("mesa: X, Y e altura entre 10 e 2000 mm")
    h, w = float(a["altura_camada"]), float(a["largura_linha"])
    # Distância entre centros de linhas vizinhas. O fio sai achatado (seção "estádio"), então a largura que ele
    # realmente cobre é w - h(1 - pi/4). Com distância = w ficava uma fresta entre paredes e no topo/base sólido
    # (achado no teste de inversão contra o PrusaSlicer, 06/12: sólido com ~10% a menos de plástico).
    s = max(0.05, w - h * (1 - math.pi / 4))
    if not (0.04 <= h <= 1.0 and 0.1 <= w <= 2.0):
        raise ValueError("altura de camada ou largura de linha fora do possível")
    V, F = _tri_de_visor(pecas)
    if a["manter_posicao"]:
        P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1)
        P[:, 2] -= P[:, 2].min()
        lo, hi = P[:, :2].min(0), P[:, :2].max(0)
        if lo[0] < -0.01 or lo[1] < -0.01 or hi[0] > a["mesa"][0] + 0.01 or hi[1] > a["mesa"][1] + 0.01:
            raise ValueError("tem peça fora da mesa (X %.0f a %.0f, Y %.0f a %.0f; a mesa vai de 0 a %.0f × %.0f)"
                             % (lo[0], hi[0], lo[1], hi[1], a["mesa"][0], a["mesa"][1]))
    else:
        P = na_mesa(V, a["mesa"])
    alt = float(P[:, 2].max())
    tam = (P[:, :2].max(0) - P[:, :2].min(0))
    if tam[0] > a["mesa"][0] or tam[1] > a["mesa"][1] or alt > a["mesa"][2]:
        raise ValueError("a peça (%.0f × %.0f × %.0f mm) não cabe na mesa %s" % (tam[0], tam[1], alt, a["mesa"]))
    zs = [float(a["primeira_camada"])]
    while zs[-1] + h <= alt + 1e-6:
        zs.append(zs[-1] + h)
    if len(zs) > CAMADAS_MAX:
        raise ValueError("camadas demais (%d); aumente a altura de camada" % len(zs))
    t0 = time.time()
    regioes = [corte_na_altura(P, F, z - (h if i else zs[0]) / 2) for i, z in enumerate(zs)]
    if float(a["pe_elefante"]) > 0 and regioes and not regioes[0].is_empty:   # a 1ª camada esmagada alarga: encolhe a borda
        menor = regioes[0].buffer(-float(a["pe_elefante"]), join_style=2)
        if not menor.is_empty:
            regioes[0] = menor
    n = len(zs)
    nt, nb = int(a["camadas_topo"]), int(a["camadas_base"])
    camadas, suporte_acima = [], Polygon()
    sup = [Polygon()] * n
    if a["suporte"]:
        tol = h / math.tan(math.radians(max(5.0, min(85.0, 90 - float(a["angulo_suporte"])))))
        for i in range(n - 1, 0, -1):
            saliente = regioes[i].difference(regioes[i - 1].buffer(tol))
            suporte_acima = unary_union([suporte_acima, saliente]) if not saliente.is_empty else suporte_acima
            sup[i - 1] = suporte_acima.difference(regioes[i - 1].buffer(float(a["folga_suporte"]) + w))
            suporte_acima = sup[i - 1]
        if a["suporte_so_mesa"]:                  # de baixo para cima: só fica a coluna que tem suporte embaixo até a mesa
            for i in range(1, n):
                sup[i] = sup[i].intersection(sup[i - 1]) if not sup[i].is_empty else sup[i]
    cx = [r.bounds for r in regioes if not r.is_empty]
    alvo = (((min(b[0] for b in cx) + max(b[2] for b in cx)) / 2, max(b[3] for b in cx) + 1000.0) if cx else (0.0, 1000.0))
    for i, z in enumerate(zs):
        reg = regioes[i]
        caminhos = []
        paredes = []
        for p in range(int(a["paredes"])):
            anel = reg.buffer(-(0.5 * w + p * s))
            if anel.is_empty:
                break
            paredes += [("parede_ext" if p == 0 else "parede", _costura(c, a["costura"], alvo)) for c in _aneis(anel)]
        dentro = reg.buffer(-(0.5 * w + int(a["paredes"]) * s - 0.5 * s)) if int(a["paredes"]) else reg
        if a["preencher_vaos"] and paredes:
            cobertos = unary_union([LineString(c).buffer(s / 2) for _, c in paredes if len(c) >= 2] + [dentro])
            paredes += [("vao", c) for c in _vaos(reg, cobertos, s, w, h)]
        acima = [regioes[j] for j in range(i + 1, min(n, i + 1 + nt))]
        abaixo = [regioes[j] for j in range(max(0, i - nb), i)]
        solido = Polygon()
        if not dentro.is_empty:
            cobre_cima = acima[0] if len(acima) == nt else Polygon()
            for r in acima[1:]:
                cobre_cima = cobre_cima.intersection(r)
            cobre_baixo = abaixo[0] if len(abaixo) == nb else Polygon()
            for r in abaixo[1:]:
                cobre_baixo = cobre_baixo.intersection(r)
            solido = dentro.difference(cobre_cima).union(dentro.difference(cobre_baixo)).buffer(0)
            if i < nb:
                solido = dentro
        esparso = dentro.difference(solido)
        caminhos += paredes[::-1]                    # de dentro para fora: a parede de fora sai por último (fica mais lisa)
        if a["pontes"] and i > 0 and not solido.is_empty:
            no_ar = solido.difference(regioes[i - 1].buffer(0.05)).buffer(-0.2).buffer(0.2)
            if not no_ar.is_empty and no_ar.area > (4 * w) ** 2:
                # a ponte entra 2 linhas no apoio dos dois lados para ancorar
                # (entra no miolo de cima do pilar também, não só no sólido: senão a linha para bem na beirada do apoio)
                faixa = no_ar.buffer(2 * s, join_style=2).intersection(dentro).buffer(0)
                caminhos += [("ponte", c) for c in _ponte(faixa, regioes[i - 1], s, float(a["bico"]))]
                solido = solido.difference(faixa).buffer(0)
                esparso = esparso.difference(faixa).buffer(0)
        # 07/12: o sólido que fica de cara para cima (topo da peça) sai como "topo" (o PrusaSlicer mostra separado)
        topo = Polygon()
        if not solido.is_empty and not dentro.is_empty:
            topo = solido.intersection(dentro.difference(regioes[i + 1] if i + 1 < n else Polygon())).buffer(0)
            topo = topo.buffer(-0.2 * s).buffer(0.2 * s)
        ang = 45 if i % 2 else -45
        if not topo.is_empty:
            caminhos += [("topo", c) for c in _linhas(topo, ang, s)]
            solido = solido.difference(topo).buffer(0)
        caminhos += [("solido", c) for c in _linhas(solido, ang, s)]
        dens_i, pad_i = float(a["preenchimento"]), a["padrao"]
        for f0, f1, fd, fp in faixas:                 # 07/12: faixa de altura manda no preenchimento desta camada
            if f0 <= z < f1:
                dens_i, pad_i = fd, fp
        rb = float(a["reforco_borda_mm"])
        if rb > 0 and float(a["reforco_borda"]) > dens_i and not esparso.is_empty:
            # 07/12: perto da parede o preenchimento fica mais denso (a força de uma peça está na casca); no miolo, o normal
            miolo_i = dentro.buffer(-rb).intersection(esparso).buffer(0)
            borda_i = esparso.difference(miolo_i).buffer(0)
            caminhos += [("preenchimento", c) for c in preenchimento(borda_i, pad_i, float(a["reforco_borda"]), i, z, s)]
            caminhos += [("preenchimento", c) for c in preenchimento(miolo_i, pad_i, dens_i, i, z, s)]
        else:
            caminhos += [("preenchimento", c) for c in preenchimento(esparso, pad_i, dens_i, i, z, s)]
        if a["suporte"] and not sup[i].is_empty:
            caminhos += [("suporte", c) for c in _linhas(sup[i], 0, w * 100.0 / max(5.0, float(a["densidade_suporte"])))]
        if i == 0:
            base = unary_union([reg, sup[0]]) if a["suporte"] else reg
            if a["aba"] and float(a["aba"]) > 0:
                for k in range(int(float(a["aba"]) / w)):
                    caminhos += [("aba", c) for c in _aneis(base.buffer((k + 0.5) * w))]
            if a["saia"]:
                caminhos += [("saia", c) for c in _aneis(base.buffer(3 + float(a["aba"] or 0)).convex_hull)]
        camadas.append(dict(z=round(z, 3), caminhos=caminhos, miolo=esparso))
        if ao_progredir and i % 20 == 0:
            ao_progredir(i, n)
    gcode, est = _gcode(camadas, a)
    return dict(camadas=camadas, gcode=gcode, resumo=dict(camadas=n, altura_mm=round(alt, 2), tamanho_mm=[round(float(tam[0]), 1), round(float(tam[1]), 1)],
                                                         segundos_fatiando=round(time.time() - t0, 1), **est), ajustes=a)


def _gcode(camadas, a):
    """06/12: retração + salto em Z nas viagens, 1ª camada devagar, parede de fora mais devagar, começo com purga (perfil da
    impressora) e fio com seção de 'estádio' (retângulo com pontas redondas), como os fatiadores de mercado: antes era
    largura × altura, que punha ~10% de plástico a mais."""
    w, h = float(a["largura_linha"]), float(a["altura_camada"])
    area_fil = math.pi * (float(a["filamento"]) / 2) ** 2
    tb, tm = int(a["temp_bico"]), int(a["temp_mesa"])
    tb1 = int(a["temp_bico_primeira"] or tb)
    ret, vret = float(a["retracao"]), float(a["vel_retracao"])
    hop, vmin_ret = float(a["salto_z"]), float(a["viagem_min_retracao"])
    az = float(a["ajuste_z"])                        # 07/12: calibração da altura do bico (somada a todo Z da peça)
    Z = lambda z: max(0.05, z + az)
    flx, flx1 = float(a["fluxo"]) / 100.0, float(a["fluxo_primeira"]) / 100.0
    nome = PERFIS.get(a.get("perfil") or "", {}).get("nome", "genérica")
    L = ["; G-code gerado pelo SCAN3D / Impressora 3D (Claude, fatiador próprio) - " + time.strftime("%Y-%m-%d %H:%M"),
         "; impressora: " + nome,
         "; ajustes: " + json.dumps({k: a[k] for k in a if k != "mesa"}, ensure_ascii=False),
         "G90 ; coordenadas absolutas", "M83 ; extrusora relativa"]
    if a["temp_bico_espera"]:                      # perfil da BLU-3: bico morno no home para não escorrer
        L += ["M104 S%d" % int(a["temp_bico_espera"]), "M140 S%d" % tm, "G4 S20", "G28 ; home", "; G29 ; tire o ';' se tiver sonda (BLTouch)",
              "G1 Z50 F240", "G1 X2.0 Y10 F3000", "M104 S%d" % tb1, "M190 S%d" % tm, "M109 S%d" % tb1]
    else:
        L += ["M140 S%d" % tm, "M104 S%d" % tb1, "G28", "M190 S%d" % tm, "M109 S%d" % tb1]
    if float(a["purga_extra"]) > 0:                  # 07/12: força para sair material (bico parado no canto, longe da peça)
        L += ["G1 Z%.2f F240" % Z(3.0), "G92 E0", "G1 E%.2f F150 ; empurra o filamento até sair material" % float(a["purga_extra"]), "G92 E0"]
    if a["purga"]:
        L += ["G1 Z%.2f F240" % Z(0.28), "G92 E0", "G1 X2.0 Y140 E10 F1500 ; purga", "G1 X2.3 Y140 F5000", "G92 E0", "G1 X2.3 Y10 E10 F1200 ; purga", "G92 E0"]
    L += ["G1 Z2 F3000"]
    E_total, seg, x0, y0, retraido = 0.0, 0.0, None, None, False
    vp, vi = float(a["vel_parede"]), float(a["vel_preenchimento"])
    vel = {"parede": vp, "parede_ext": float(a["vel_externa"] or vp), "vao": float(a["vel_externa"] or vp), "ponte": float(a["vel_ponte"]), "topo": float(a["vel_topo"] or vi), "solido": vi, "preenchimento": vi, "suporte": vi, "saia": vp, "aba": vp}
    v1 = float(a["vel_primeira"] or 0)
    tipo_ant = None
    for k, c in enumerate(camadas):
        hz = float(a["primeira_camada"]) if k == 0 else h
        # 07/12: como o PrusaSlicer, viagem de uma linha de preenchimento para outra que fica toda dentro do preenchimento
        # não retrai nem levanta o bico (o fio que escorrer cai dentro da peça). Antes retraía em todas: tempo a mais e desgaste.
        miolo = c.get("miolo")
        miolo = shapely.prepared.prep(miolo.buffer(0.5 * w)) if miolo is not None and not miolo.is_empty else None
        tipo_ant = None
        secao = max(0.0, (w - hz) * hz) + math.pi * (hz / 2) ** 2     # fio achatado: retângulo + 2 meias-luas
        secao_ponte = float(a["fluxo_ponte"]) * math.pi * (float(a["bico"]) / 2) ** 2   # na ponte o fio pende redondo
        L.append(";LAYER:%d" % k)
        if ret and not retraido:                     # troca de camada com o bico retraído
            L.append("G1 E-%.3f F%d" % (ret, vret * 60))
            retraido = True
        L.append("G1 Z%.3f F600" % Z(c["z"]))
        if k == 1:
            if tb1 != tb:
                L.append("M104 S%d" % tb)
        if k == int(a["ventoinha_desde"]):
            vf = max(0.0, min(100.0, float(a["ventoinha"])))
            L.append("M106 S%d" % round(255 * vf / 100) if vf > 0 else "M107")
        for tipo, pts in c["caminhos"]:
            if len(pts) < 2:
                continue
            x, y = pts[0][0], pts[0][1]
            d = math.hypot(x - x0, y - y0) if x0 is not None else 1e9
            if d > 1e-3:
                longe = d >= vmin_ret
                if longe and miolo is not None and tipo == "preenchimento" and tipo_ant == "preenchimento" and miolo.contains(LineString([(x0, y0), (x, y)])):
                    longe = False
                if ret and longe and not retraido:
                    L.append("G1 E-%.3f F%d" % (ret, vret * 60))
                    retraido = True
                if hop and longe:
                    L.append("G1 Z%.3f F600" % Z(c["z"] + hop))
                L.append("G0 X%.3f Y%.3f F%d" % (x, y, a["vel_viagem"] * 60))
                if hop and longe:
                    L.append("G1 Z%.3f F600" % Z(c["z"]))
                if x0 is not None:
                    seg += d / a["vel_viagem"]
            if retraido:
                L.append("G1 E%.3f F%d" % (ret, vret * 60))
                retraido = False
            v = (v1 if (k == 0 and v1) else vel.get(tipo, 40) * (0.5 if k == 0 else 1))
            L.append(";TYPE:%s" % tipo)
            xa, ya = round(pts[0][0], 3), round(pts[0][1], 3)
            la = pts[0][2] if len(pts[0]) > 2 else w
            for pt in pts[1:]:
                xb, yb = round(pt[0], 3), round(pt[1], 3)   # 06/12: ponto que arredonda igual ao anterior não vira linha
                lb = pt[2] if len(pt) > 2 else w
                d = math.hypot(xb - xa, yb - ya)
                if d < 1e-3:
                    continue
                sec = secao_ponte if tipo == "ponte" else secao
                if len(pt) > 2:                           # vão: largura variável (média das duas pontas do trecho)
                    lm = (la + lb) / 2
                    sec = max(0.0, (lm - hz) * hz) + math.pi * (hz / 2) ** 2 if lm >= hz else math.pi / 4 * lm * hz
                la = lb
                e = d * sec / area_fil * (flx1 if k == 0 else flx)
                E_total += e
                seg += d / v
                L.append("G1 X%.3f Y%.3f E%.5f F%d" % (xb, yb, e, v * 60))
                xa, ya = xb, yb
            x0, y0 = xa, ya
            tipo_ant = tipo
    zf = (camadas[-1]["z"] + 2 if camadas else 10)
    if ret and not retraido:
        L.append("G1 E-%.3f F%d" % (ret, vret * 60))
    L += ["G1 Z%.2f F600 ; levanta o bico" % min(zf, float(a["mesa"][2])), "G1 X5 Y%.1f F%d ; apresenta a peça" % (float(a["mesa"][1]) * 0.85, a["vel_viagem"] * 60),
          "M140 S0", "M104 S0", "M107", "M84 X Y E"]
    gramas = E_total * area_fil / 1000.0 * a["densidade_material"]
    return "\n".join(L) + "\n", dict(filamento_m=round(E_total / 1000.0, 2), gramas=round(gramas, 1), tempo_min=round(seg / 60.0 * 1.15, 1))


def previa(camadas, max_pontos=400000):
    """Caminhos de todas as camadas em formato compacto para o visor (tipo, z, pontos), com teto de pontos."""
    tipos = {"parede": 0, "parede_ext": 0, "vao": 0, "ponte": 1, "topo": 1, "solido": 1, "preenchimento": 2, "suporte": 3, "saia": 4, "aba": 5}
    total = sum(len(pts) for c in camadas for _, pts in c["caminhos"])
    passo = max(1, math.ceil(total / max_pontos))           # peça grande: todas as camadas, com menos pontos por caminho
    out = []
    for c in camadas:
        for t, pts in c["caminhos"]:
            q = pts[::passo] if passo > 1 and len(pts) > 2 else pts
            if passo > 1 and len(pts) > 2 and q[-1] != pts[-1]:
                q = list(q) + [pts[-1]]
            out.append([tipos.get(t, 2), c["z"], [round(v, 2) for p in q for v in p[:2]]])
    return out, passo > 1


def salvar_3mf(caminho, pecas, nome="SCAN3D"):
    """3MF (o formato que os fatiadores modernos preferem): um objeto por peça, em mm, Z para cima."""
    objs, itens = [], []
    for k, p in enumerate(pecas, 1):
        v = np.frombuffer(base64.b64decode(p["posicoes"]), "<f4").reshape(-1, 3)
        f = np.frombuffer(base64.b64decode(p["indices"]), "<u4").reshape(-1, 3)
        vs = "".join('<vertex x="%.4f" y="%.4f" z="%.4f"/>' % (x, -z, y) for x, y, z in v)
        ts = "".join('<triangle v1="%d" v2="%d" v3="%d"/>' % tuple(t) for t in f)
        nomeo = "".join(ch for ch in str(p.get("nome", "peca")) if ch.isalnum() or ch in " _-")[:60]
        objs.append('<object id="%d" name="%s" type="model"><mesh><vertices>%s</vertices><triangles>%s</triangles></mesh></object>' % (k, nomeo, vs, ts))
        itens.append('<item objectid="%d"/>' % k)
    modelo = ('<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xml:lang="pt-BR" '
              'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><metadata name="Application">SCAN3D</metadata>'
              '<metadata name="Title">%s</metadata><resources>%s</resources><build>%s</build></model>') % (nome, "".join(objs), "".join(itens))
    tipos = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", tipos)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", modelo)
    return caminho

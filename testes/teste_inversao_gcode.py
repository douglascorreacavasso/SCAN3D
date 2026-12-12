# -*- coding: utf-8 -*-
"""TESTE DE INVERSÃO do fatiador (Claude, 06/12/2026; infraestrutura, fora do Nerael).

A ideia: o G-code é a "tradução" da peça para a impressora. Se a tradução está certa, dá para fazer o caminho de volta:
ler o G-code, refazer o contorno de cada camada pela parede de fora (o bico passa a meia largura de linha para dentro da
borda) e comparar com o corte da peça original na mesma altura. Faz isso para o NOSSO fatiador e para o PrusaSlicer (o
fatiador que já foi testado na impressora do doug, com o perfil dela), nas peças de teste dela.

Mede, por peça e por fatiador:
- contorno_iou_pct: quanto o contorno refeito do G-code bate com o corte da peça (média das camadas);
- erro_borda_mm: distância média entre a borda refeita e a borda certa;
- tamanho_mm vs tamanho da peça (X, Y, Z);
- camadas, filamento (m) e tempo estimado (min) dos dois fatiadores;
- cobertura_casca_pct: quanto da faixa de 1 mm junto da borda de cada camada fica coberta de plástico (as linhas lidas
  do G-code, com a largura que o fio cobre de verdade). Parede fina que o fatiador não imprime, ou fresta entre
  paredes, derruba esse número; o contorno sozinho não vê isso;
- plastico_fora_pct: quanto do plástico cai fora da peça (mais de 0,1 mm além da borda);
- ponte_ancorada_pct: nas camadas com área sobre o vazio (ponte), quanto do comprimento das linhas retas que cruzam o
  vazio tem as DUAS pontas apoiadas na camada de baixo. Linha solta no ar numa ponta cai; é o que o fatiador de mercado
  evita escolhendo a direção da ponte.

Uso: python testes/teste_inversao_gcode.py [--pasta PASTA_DE_STL] [--perfil blu3_direct]
Saída: testes/resultados/inversao_<perfil>.json (+ .md com a tabela).
"""
import argparse
import base64
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
from scan3d import fatiador as FT  # noqa: E402
from scan3d import modelagem as M  # noqa: E402

PASTA_BLU3 = r"D:\PROGRAMAS\MY_AI\08_HARDWARE_MAQUINAS_E_INTEGRACOES\TwoTrees BLU-3 V2"
PRUSA = r"C:\Program Files\Prusa3D\PrusaSlicer\prusa-slicer-console.exe"


# ------------------------------------------------------------------ perfil do PrusaSlicer achatado (o pacote tem "inherits")
def perfil_prusa_plano(ini, impressora, impressao, filamento):
    secoes, atual = {}, None
    for linha in open(ini, encoding="utf-8", errors="replace"):
        linha = linha.rstrip("\n")
        m = re.match(r"^\[(.+)\]\s*$", linha)
        if m:
            atual = m.group(1)
            secoes[atual] = {}
            continue
        if atual and "=" in linha and not linha.lstrip().startswith("#"):
            k, v = linha.split("=", 1)
            secoes[atual][k.strip()] = v.strip()

    def resolver(nome):
        s = dict(secoes[nome])
        pai = s.pop("inherits", None)
        if pai:
            base = resolver(nome.split(":")[0] + ":" + pai.strip())
            base.update(s)
            return base
        return s
    plano = {}
    for nome in ("printer:" + impressora, "print:" + impressao, "filament:" + filamento):
        plano.update(resolver(nome))
    for k in ("printer_model", "printer_variant", "printer_notes", "default_print_profile", "default_filament_profile",
              "compatible_printers", "compatible_printers_condition", "compatible_prints", "compatible_prints_condition", "inherits"):
        plano.pop(k, None)
    return plano


# ------------------------------------------------------------------ ler G-code de volta
def ler_gcode(caminho, segmentos=None):
    """Devolve {z: [(tipo, [(x, y), ...]), ...]} só com movimentos que põem plástico, e o total de E.
    segmentos (dict opcional): recebe {z: [(tipo, x0, y0, x1, y1, e_mm)]} para medir a largura real de cada trecho."""
    camadas, x, y, z, e_abs, rel = {}, 0.0, 0.0, 0.0, 0.0, False
    tipo, caminho_atual, e_total = "?", None, 0.0
    for linha in open(caminho, encoding="utf-8", errors="replace"):
        s = linha.split(";", 1)
        cmd = s[0].strip()
        if len(s) > 1 and s[1].startswith("TYPE:"):
            tipo = s[1][5:].strip()
            caminho_atual = None
        if not cmd:
            continue
        p = cmd.split()
        g = p[0].upper()
        if g == "M83":
            rel = True
        elif g == "M82":
            rel = False
        elif g == "G92":
            for t in p[1:]:
                if t[0] in "Ee":
                    e_abs = float(t[1:])
        elif g in ("G0", "G1"):
            nx, ny, nz, de, tem_e = x, y, z, 0.0, False
            for t in p[1:]:
                c, v = t[0].upper(), t[1:]
                try:
                    v = float(v)
                except ValueError:
                    continue
                if c == "X":
                    nx = v
                elif c == "Y":
                    ny = v
                elif c == "Z":
                    nz = v
                elif c == "E":
                    de = v if rel else v - e_abs
                    e_abs = e_abs + v if rel else v
                    tem_e = True
            andou = abs(nx - x) + abs(ny - y) > 1e-6
            # trecho curtinho de curva sai com E0.00000 (arredondado) e continua sendo parede: não quebra o caminho
            if tem_e and de >= 0 and andou and nz == z and (de > 0 or caminho_atual is not None):
                e_total += de
                if segmentos is not None:
                    segmentos.setdefault(round(z, 3), []).append((tipo, x, y, nx, ny, de))
                lst = camadas.setdefault(round(z, 3), [])
                if caminho_atual is None or caminho_atual[1][-1] != (x, y) or caminho_atual[0] != tipo:
                    caminho_atual = (tipo, [(x, y)])
                    lst.append(caminho_atual)
                caminho_atual[1].append((nx, ny))
            elif andou or nz != z or de < 0:            # parado no lugar com um tiquinho de E não quebra o caminho
                caminho_atual = None
            x, y, z = nx, ny, nz
    return camadas, e_total


def _externa(tipo):
    t = tipo.lower()
    return t in ("parede_ext", "external perimeter")


def contorno_da_camada(caminhos, largura):
    """Anéis da parede de fora -> polígono (par/ímpar para furos) alargado meia linha = borda da peça."""
    aneis = []
    for tipo, pts in caminhos:
        if _externa(tipo) and len(pts) >= 4:
            pg = Polygon(pts).buffer(0)
            if not pg.is_empty and pg.area > 1e-3:
                aneis.append(pg)
    if not aneis:
        return Polygon()
    aneis.sort(key=lambda g: -g.area)
    reg = Polygon()
    for g in aneis:
        reg = reg.symmetric_difference(g)
    # cada anel está meia linha para dentro da borda (furos: meia linha para fora); alargar fecha os dois casos
    return reg.buffer(largura / 2, join_style=2)


_NAO_PECA = ("saia", "aba", "suporte", "skirt/brim", "support material", "support material interface", "custom", "wipe tower", "")


AREA_FIO = math.pi * (1.75 / 2) ** 2


def plastico_da_camada(segs, altura):
    """Cada trecho vira uma faixa com a largura que o plástico dele cobre de verdade: (E x seção do filamento) / (comprimento x
    altura da camada). Vale igual para os dois fatiadores, inclusive para linha de largura variável (preencher vão)."""
    faixas = []
    for t, x0, y0, x1, y1, e in segs:
        if t.lower() in _NAO_PECA:
            continue
        d = math.hypot(x1 - x0, y1 - y0)
        if d < 1e-4 or e <= 0:
            continue
        larg = min(3.0, e * AREA_FIO / (d * altura))
        faixas.append(LineString([(x0, y0), (x1, y1)]).buffer(larg / 2, quad_segs=4))
    return unary_union(faixas) if faixas else Polygon()


def cobertura(certo, plastico, faixa=1.0):
    if certo.is_empty:
        return None
    casca = certo.difference(certo.buffer(-faixa))
    if casca.area < 1e-6:
        return None
    cob = casca.intersection(plastico).area / casca.area
    fora = plastico.difference(certo.buffer(0.1)).area / max(plastico.area, 1e-9) if not plastico.is_empty else 0.0
    return cob, fora


_PAREDES = ("parede", "parede_ext", "vao", "perimeter", "external perimeter", "overhang perimeter", "gap fill")


def pontes_da_camada(segs, certo, apoio):
    """(comprimento ancorado, comprimento total) das linhas retas (> 1 mm) de miolo que cruzam o vazio desta camada."""
    if certo.is_empty or apoio.is_empty:
        return 0.0, 0.0
    vazio = certo.difference(apoio.buffer(0.05)).buffer(-0.3)
    if vazio.is_empty or vazio.area < 1.0:
        return 0.0, 0.0
    ancora = apoio.buffer(0.5)
    ok = tot = 0.0
    for t, x0, y0, x1, y1, e in segs:
        if t.lower() in _NAO_PECA or t.lower() in _PAREDES:
            continue
        ln = LineString([(x0, y0), (x1, y1)])
        if ln.length < 1.0 or not ln.intersects(vazio):
            continue
        n_ar = ln.intersection(vazio).length
        tot += n_ar
        if ancora.contains(Point(x0, y0)) and ancora.contains(Point(x1, y1)):
            ok += n_ar
    return ok, tot


def comparar(certo, refeito):
    if certo.is_empty and refeito.is_empty:
        return None
    if certo.is_empty or refeito.is_empty:
        return dict(iou=0.0, borda=None)
    inter = certo.intersection(refeito).area
    uni = certo.union(refeito).area
    a, b = certo.boundary, refeito.boundary
    pa = [a.interpolate(t, normalized=True) for t in np.linspace(0, 1, 120, endpoint=False)]
    d = float(np.mean([b.distance(p) for p in pa]))
    return dict(iou=inter / max(uni, 1e-9), borda=d)


# ------------------------------------------------------------------ uma peça
def stl_para_pecas(stl):
    m = M.ler_stl(stl)
    v = np.asarray(m.v, np.float64)
    vs = np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1).astype("<f4")          # Z para cima -> Y para cima (SCAN3D)
    return [dict(posicoes=base64.b64encode(vs.tobytes()).decode(), indices=base64.b64encode(np.asarray(m.f, "<u4").tobytes()).decode())], m


def rodar_peca(stl, perfil, plano_prusa, saida):
    nome = os.path.splitext(os.path.basename(stl))[0]
    pecas, malha = stl_para_pecas(stl)
    mesa = FT.PERFIS[perfil]["mesa"]
    w = float(FT.PERFIS[perfil]["largura_linha"])
    V = np.asarray(malha.v, np.float64)
    # o mesmo lugar na mesa para os dois fatiadores: centro da caixa no centro da mesa, base em z=0
    P = FT.na_mesa(np.stack([V[:, 0], V[:, 2], -V[:, 1]], 1), mesa)
    F = np.asarray(malha.f, np.int64)
    tam_certo = (P.max(0) - P.min(0)).round(2).tolist()
    res = dict(peca=nome, tamanho_certo_mm=tam_certo)
    # nosso
    t0 = time.time()
    r = FT.fatiar(pecas, dict(perfil=perfil))
    g_nosso = os.path.join(saida, nome + "_SCAN3D.gcode")
    open(g_nosso, "w", encoding="utf-8").write(r["gcode"])
    res["scan3d"] = dict(segundos=round(time.time() - t0, 1), camadas=r["resumo"]["camadas"], filamento_m=r["resumo"]["filamento_m"],
                         tempo_min=r["resumo"]["tempo_min"], gcode=g_nosso)
    # PrusaSlicer (programa de fora, só como régua; já instalado no PC do doug)
    g_prusa = os.path.join(saida, nome + "_PrusaSlicer.gcode")
    if plano_prusa and os.path.isfile(PRUSA):
        ini = os.path.join(saida, "perfil_plano.ini")
        t0 = time.time()
        pr = subprocess.run([PRUSA, "--export-gcode", "--load", ini, "--center", "%g,%g" % (mesa[0] / 2, mesa[1] / 2), "-o", g_prusa, stl],
                            capture_output=True, text=True, timeout=600)
        if pr.returncode == 0 and os.path.isfile(g_prusa):
            m = re.search(r"filament used \[mm\] = ([\d.]+)", open(g_prusa, encoding="utf-8", errors="replace").read())
            res["prusaslicer"] = dict(segundos=round(time.time() - t0, 1), gcode=g_prusa, filamento_m=round(float(m.group(1)) / 1000, 2) if m else None)
            mt = re.search(r"estimated printing time \(normal mode\) = (.+)", open(g_prusa, encoding="utf-8", errors="replace").read())
            res["prusaslicer"]["tempo_texto"] = mt.group(1).strip() if mt else None
        else:
            res["prusaslicer"] = dict(erro=(pr.stderr or pr.stdout)[-400:])
    # inversão: G-code -> contorno de cada camada -> compara com o corte da peça
    for chave, gc in (("scan3d", g_nosso), ("prusaslicer", g_prusa)):
        if chave not in res or "erro" in res[chave] or not os.path.isfile(gc):
            continue
        segs = {}
        camadas, e_total = ler_gcode(gc, segs)
        zs = sorted(z for z in camadas if any(_externa(t) for t, _ in camadas[z]))
        ious, bordas, piores = [], [], []
        xs, ys = [], []
        cobs, foras = [], []
        ponte_ok = ponte_tot = 0.0
        hcam = float(FT.PERFIS[perfil]["altura_camada"])
        for z in zs:
            ref = contorno_da_camada(camadas[z], w)
            if not ref.is_empty:
                b = ref.bounds
                xs += [b[0], b[2]]
                ys += [b[1], b[3]]
            certo = FT.corte_na_altura(P, F, max(0.05, z - 0.1))
            cb = cobertura(certo, plastico_da_camada(segs.get(z, []), hcam))
            if z - hcam > 0.05:
                po, pt = pontes_da_camada(segs.get(z, []), certo, FT.corte_na_altura(P, F, max(0.05, z - hcam - 0.1)))
                ponte_ok += po
                ponte_tot += pt
            if cb is not None:
                cobs.append(cb[0])
                foras.append(cb[1])
            c = comparar(certo, ref)
            if c is None:
                continue
            ious.append(c["iou"])
            if c["borda"] is not None:
                bordas.append(c["borda"])
            piores.append((c["iou"], z))
        piores.sort()
        res[chave].update(camadas_lidas=len(zs), contorno_iou_pct=round(100 * float(np.mean(ious)), 2) if ious else None,
                          erro_borda_mm=round(float(np.mean(bordas)), 3) if bordas else None,
                          tamanho_refeito_mm=[round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2), round(max(zs), 2)] if zs else None,
                          piores_camadas=[dict(z=z, iou_pct=round(100 * i, 1)) for i, z in piores[:3]],
                          filamento_lido_m=round(e_total / 1000, 2),
                          cobertura_casca_pct=round(100 * float(np.mean(cobs)), 2) if cobs else None,
                          plastico_fora_pct=round(100 * float(np.mean(foras)), 2) if foras else None,
                          ponte_ancorada_pct=round(100 * ponte_ok / ponte_tot, 1) if ponte_tot > 0 else None,
                          ponte_mm=round(ponte_tot, 1))
    return res


# ------------------------------------------------------------------ 07/12: usados pela Impressora 3D (Conferir G-code e Comparar)
def conferir_gcode(gcode, P, F, w, hcam):
    """Teste de inversão de UM G-code contra a peça já posta na mesa (P em mm, Z para cima). Devolve as mesmas medidas de
    rodar_peca e, por camada, o quanto bate (para a tela pintar as camadas ruins)."""
    segs = {}
    camadas, e_total = ler_gcode(gcode, segs)
    zs = sorted(z for z in camadas if any(_externa(t) for t, _ in camadas[z]))
    ious, bordas, cobs, foras, por_camada = [], [], [], [], []
    ponte_ok = ponte_tot = 0.0
    for z in zs:
        ref = contorno_da_camada(camadas[z], w)
        certo = FT.corte_na_altura(P, F, max(0.05, z - 0.1))
        cb = cobertura(certo, plastico_da_camada(segs.get(z, []), hcam))
        if z - hcam > 0.05:
            po, pt = pontes_da_camada(segs.get(z, []), certo, FT.corte_na_altura(P, F, max(0.05, z - hcam - 0.1)))
            ponte_ok += po
            ponte_tot += pt
        if cb is not None:
            cobs.append(cb[0])
            foras.append(cb[1])
        c = comparar(certo, ref)
        if c is None:
            continue
        ious.append(c["iou"])
        if c["borda"] is not None:
            bordas.append(c["borda"])
        por_camada.append(dict(z=z, contorno_pct=round(100 * c["iou"], 1), casca_pct=round(100 * cb[0], 1) if cb else None))
    ruins = sorted(por_camada, key=lambda d: d["contorno_pct"])[:5]
    return dict(camadas_lidas=len(zs), contorno_iou_pct=round(100 * float(np.mean(ious)), 2) if ious else None,
                erro_borda_mm=round(float(np.mean(bordas)), 3) if bordas else None,
                cobertura_casca_pct=round(100 * float(np.mean(cobs)), 2) if cobs else None,
                plastico_fora_pct=round(100 * float(np.mean(foras)), 2) if foras else None,
                ponte_ancorada_pct=round(100 * ponte_ok / ponte_tot, 1) if ponte_tot > 0 else None,
                ponte_mm=round(ponte_tot, 1), filamento_lido_m=round(e_total / 1000, 2),
                piores_camadas=ruins, por_camada=por_camada)


def resumo_gcode(gcode):
    """Filamento (m), camadas e tempo de um G-code: lê os comentários do PrusaSlicer e os nossos, e o E de verdade."""
    txt = open(gcode, encoding="utf-8", errors="replace").read()
    camadas, e_total = ler_gcode(gcode)
    r = dict(camadas=len(camadas), filamento_m=round(e_total / 1000, 2))
    m = re.search(r"estimated printing time \(normal mode\) = (.+)", txt)
    if m:
        r["tempo_texto"] = m.group(1).strip()
    m = re.search(r"tempo estimado[^0-9]*([0-9.,]+) ?min", txt, re.I)
    if m:
        r["tempo_min"] = float(m.group(1).replace(",", "."))
    m = re.search(r"filament used \[g\] = ([\d.]+)", txt)
    if m:
        r["filamento_g"] = float(m.group(1))
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pasta", default=os.path.join(PASTA_BLU3, "Itens para Imprimir - Testes"))
    ap.add_argument("--perfil", default="blu3_direct")
    a = ap.parse_args()
    saida = os.path.join(AQUI, "resultados", "inversao_" + a.perfil)
    os.makedirs(saida, exist_ok=True)
    ini = os.path.join(PASTA_BLU3, "Perfil PrusaSlicer - TwoTrees BLU-3 V2.ini")
    plano = None
    if os.path.isfile(ini):
        imp = "TwoTrees BLU-3 V2 - Direct Drive (0.4mm nozzle)" if a.perfil == "blu3_direct" else "TwoTrees BLU-3 V2 - Bowden (0.4mm nozzle)"
        plano = perfil_prusa_plano(ini, imp, "0.20mm QUALITY @TWOTREES", "Generic PLA @TWOTREES")
        with open(os.path.join(saida, "perfil_plano.ini"), "w", encoding="utf-8") as fh:
            for k, v in plano.items():
                fh.write("%s = %s\n" % (k, v))
    stls = sorted(os.path.join(a.pasta, f) for f in os.listdir(a.pasta) if f.lower().endswith(".stl"))
    tudo = []
    for s in stls:
        try:
            r = rodar_peca(s, a.perfil, plano, saida)
        except Exception as ex:
            r = dict(peca=os.path.basename(s), erro="%s: %s" % (type(ex).__name__, ex))
        tudo.append(r)
        print(json.dumps(r, ensure_ascii=False)[:700], flush=True)
    json.dump(dict(quando=time.strftime("%Y-%m-%d %H:%M"), perfil=a.perfil, pecas=tudo), open(saida + ".json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    linhas = ["| Peça | Fatiador | Contorno bate (%) | Casca coberta (%) | Plástico fora (%) | Ponte ancorada (%) | Erro da borda (mm) | Tamanho refeito (mm) | Tamanho certo (mm) | Camadas | Filamento (m) |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in tudo:
        for k in ("scan3d", "prusaslicer"):
            x = r.get(k) or {}
            if "contorno_iou_pct" in x:
                linhas.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (r["peca"], "SCAN3D" if k == "scan3d" else "PrusaSlicer", x["contorno_iou_pct"],
                              x.get("cobertura_casca_pct"), x.get("plastico_fora_pct"), x.get("ponte_ancorada_pct"),
                              x["erro_borda_mm"], x["tamanho_refeito_mm"], r.get("tamanho_certo_mm"), x.get("camadas_lidas"), x.get("filamento_m", x.get("filamento_lido_m"))))
    open(saida + ".md", "w", encoding="utf-8").write("\n".join(linhas) + "\n")
    print("\n".join(linhas))


if __name__ == "__main__":
    main()

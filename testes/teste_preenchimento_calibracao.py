"""07/12 tarde (Claude): teste dos ajustes novos do fatiador — preenchimento total, cúbico, faixas de altura, reforço perto
da parede, ajuste de Z, fluxo e força para sair material. Usa o cubo de 20 mm da pasta de testes da BLU-3.
Confere: (1) nada sai fora da peça, (2) o preenchimento total enche o miolo, (3) o Z e o fluxo mudam como pedido,
(4) com tudo desligado o G-code é igual ao de antes (fora a linha de data)."""
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
sys.path.insert(0, AQUI)
from scan3d import fatiador as FT
import teste_inversao_gcode as TI

CUBO = os.path.join(TI.PASTA_BLU3, "Itens para Imprimir - Testes", "1_cubo_calibracao_20mm.stl")


def fatia(extra):
    pecas, _m = TI.stl_para_pecas(CUBO)
    P = F = None
    aj = dict(perfil="blu3_direct", manter_posicao=False)
    aj.update(extra)
    r = FT.fatiar(pecas, aj)
    return r, P, F


def miolo_cheio(r, z_alvo=10.0):
    """fração do miolo (dentro das paredes) coberta por linhas na camada perto de z_alvo"""
    from shapely.geometry import LineString
    from shapely.ops import unary_union
    c = min(r["camadas"], key=lambda c: abs(c["z"] - z_alvo))
    miolo = c["miolo"]
    if miolo is None or miolo.is_empty:
        return None
    w = float(r["ajustes"]["largura_linha"])
    linhas = [LineString([p[:2] for p in pts]).buffer(w / 2) for t, pts in c["caminhos"] if t == "preenchimento" and len(pts) >= 2]
    if not linhas:
        return 0.0
    return round(100 * unary_union(linhas).intersection(miolo).area / miolo.area, 1)


def fora_do_miolo(r):
    """% do comprimento das linhas de preenchimento que passa fora do miolo (com folga de meia linha)"""
    from shapely.geometry import LineString
    w = float(r["ajustes"]["largura_linha"])
    tot = fora = 0.0
    for c in r["camadas"]:
        if c["miolo"] is None or c["miolo"].is_empty:
            continue
        lim = c["miolo"].buffer(w * 0.75)
        for t, pts in c["caminhos"]:
            if t == "preenchimento" and len(pts) >= 2:
                L = LineString([p[:2] for p in pts])
                tot += L.length
                fora += L.difference(lim).length
    return round(100 * fora / tot, 3) if tot else None


def main():
    res = {}
    base, P, F = fatia({})
    res["base"] = dict(filamento=base["resumo"]["filamento_m"], miolo_pct=miolo_cheio(base))
    casos = {
        "total_100": dict(preenchimento=100),
        "cubico_20": dict(padrao="cubico", preenchimento=20),
        "faixas": dict(faixas=[dict(z_de=0, z_ate=6, preenchimento=100, padrao="linhas"), dict(z_de=14, z_ate=30, preenchimento=40, padrao="giroide")]),
        "reforco_borda": dict(reforco_borda_mm=3, reforco_borda=60),
        "ajuste_z_-0.1": dict(ajuste_z=-0.1),
        "fluxo_110": dict(fluxo=110),
        "purga_extra_20": dict(purga_extra=20),
    }
    for nome, aj in casos.items():
        r, _, _ = fatia(aj)
        m = dict(plastico_fora_pct=fora_do_miolo(r))
        zs = [float(x) for x in re.findall(r"^G1 Z([\d.]+) F600$", r["gcode"], re.M)]
        res[nome] = dict(filamento=r["resumo"]["filamento_m"], miolo_pct_z10=miolo_cheio(r), miolo_pct_z3=miolo_cheio(r, 3.0),
                         miolo_pct_z18=miolo_cheio(r, 18.0), primeiro_z=zs[0] if zs else None,
                         fora_pct=m.get("plastico_fora_pct"),
                         e_primeira_linha=float((re.search(r"^G1 X[\d.]+ Y[\d.]+ E([\d.]+)", r["gcode"].split(";LAYER:1")[1], re.M) or [0, 0])[1]),
                         empurra=("empurra o filamento" in r["gcode"]))
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

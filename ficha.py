# -*- coding: utf-8 -*-
"""SCAN3D — FICHA DO ROBÔ -> peças 3D nomeadas (OBJ, GLB, STL fechado ou oco, visor.json) + nota de fidelidade por vista.

Escrito pelo Claude em 17/11/2026 (infraestrutura), no formato combinado com a ROBOFICINA.

Ficha (JSON, mm, X direita, Y cima, Z frente):
{
  "robo": "emo", "nome": "EMO Go Home",
  "pecas": [
    {"nome": "cabeca", "camada": "casca", "cor": "#2b2d33", "pai": "corpo",
     "junta": {"tipo": "giro", "eixo": [0,1,0], "origem": [0,55,0], "min": -90, "max": 90},     (só repassa ao three.js)
     "passos": [ ...receita do motor (modelagem.construir)... ],
     "imprimir": {"oco": 1.6} | true | false,      (STL oco com parede de 1,6 mm, maciço, ou sem STL)
     "res": 160}
  ],
  "vistas": [ {"nome": "frente", "imagem": "C:\\...\\q_0111.jpg", "yaw": 0, "pitch": 8,
               "caixa": [x,y,w,h] (opcional), "ponto": [x,y] (opcional), "foco_rel": null} ]
}
Saída (pasta): <peca>.obj/.stl/.visor.json, <robo>.glb (todas as peças com nome e cor), <robo>_montado.stl,
fidelidade.json, vista_<nome>_sobreposicao.png, vista_<nome>_replica.png, resumo.json.
"""
import json
import os
import struct
import time

import cv2
import numpy as np

from . import contorno as C
from . import modelagem as M
from . import render as R


def cor_rgb(c, padrao=(200, 200, 205)):
    if isinstance(c, (list, tuple)) and len(c) >= 3:
        return [int(max(0, min(255, float(x)))) for x in c[:3]]
    if isinstance(c, str) and c.startswith("#") and len(c) in (4, 7):
        h = c[1:]
        if len(h) == 3:
            h = "".join(x * 2 for x in h)
        try:
            return [int(h[i:i + 2], 16) for i in (0, 2, 4)]
        except ValueError:
            return list(padrao)
    return list(padrao)


def _nome(s):
    return M._nome_seguro(s)[:60]


def construir_pecas(ficha, res_padrao=128):
    pecas = ficha.get("pecas") or []
    if not pecas:
        raise ValueError("ficha sem peças")
    if len(pecas) > 200:
        raise ValueError("ficha com peças demais (máx. 200)")
    out = []
    for p in pecas:
        nome = _nome(p.get("nome") or "peca_%d" % len(out))
        receita = {"nome": nome, "passos": p.get("passos") or []}
        t = time.time()
        malha, grade = M.construir(receita, res=int(p.get("res", res_padrao)), suavizar=int(p.get("suavizar", 3)))
        cor = cor_rgb(p.get("cor"))
        malha.cores = np.tile(np.uint8(cor), (len(malha.v), 1))
        out.append(dict(nome=nome, malha=malha, grade=grade, cor=cor, peca=p, segundos=round(time.time() - t, 2)))
    return out


# ===================================================================== GLB (glTF binário) com peças nomeadas
def salvar_glb(caminho, pecas, nome_cena="robo"):
    """Uma malha e um nó por peça, com nome, cor (material PBR) e normais. Unidade do glTF é metro: converte mm -> m."""
    buf = bytearray()
    views, acess, meshes, nodes, mats = [], [], [], [], []

    def add_view(dados, alvo):
        while len(buf) % 4:
            buf.append(0)
        off = len(buf)
        buf.extend(dados)
        views.append(dict(buffer=0, byteOffset=off, byteLength=len(dados), target=alvo))
        return len(views) - 1

    for p in pecas:
        m = p["malha"]
        if not len(m.f):
            continue
        v = (m.v / 1000.0).astype("<f4")
        n = m.normais_vertices().astype("<f4")
        i = m.f.astype("<u4").ravel()
        bv = add_view(v.tobytes(), 34962)
        acess.append(dict(bufferView=bv, componentType=5126, count=len(v), type="VEC3", min=v.min(0).tolist(), max=v.max(0).tolist()))
        a_pos = len(acess) - 1
        bn = add_view(n.tobytes(), 34962)
        acess.append(dict(bufferView=bn, componentType=5126, count=len(n), type="VEC3"))
        a_nor = len(acess) - 1
        bi = add_view(i.tobytes(), 34963)
        acess.append(dict(bufferView=bi, componentType=5125, count=len(i), type="SCALAR"))
        a_idx = len(acess) - 1
        c = [x / 255.0 for x in p["cor"]]
        mats.append(dict(name=p["nome"], pbrMetallicRoughness=dict(baseColorFactor=c + [1.0], metallicFactor=0.0, roughnessFactor=0.55)))
        meshes.append(dict(name=p["nome"], primitives=[dict(attributes=dict(POSITION=a_pos, NORMAL=a_nor), indices=a_idx, material=len(mats) - 1)]))
        extras = {k: p["peca"][k] for k in ("camada", "pai", "junta") if k in p["peca"]}
        nodes.append(dict(name=p["nome"], mesh=len(meshes) - 1, extras=extras))
    gltf = dict(asset=dict(version="2.0", generator="SCAN3D (Claude) 1.0"), scene=0,
                scenes=[dict(name=nome_cena, nodes=list(range(len(nodes))))], nodes=nodes, meshes=meshes, materials=mats,
                accessors=acess, bufferViews=views, buffers=[dict(byteLength=len(buf))])
    js = json.dumps(gltf, ensure_ascii=False).encode("utf-8")
    while len(js) % 4:
        js += b" "
    while len(buf) % 4:
        buf.append(0)
    total = 12 + 8 + len(js) + 8 + len(buf)
    with open(caminho, "wb") as fh:
        fh.write(struct.pack("<III", 0x46546C67, 2, total))
        fh.write(struct.pack("<II", len(js), 0x4E4F534A))
        fh.write(js)
        fh.write(struct.pack("<II", len(buf), 0x004E4942))
        fh.write(bytes(buf))
    return caminho


def ler_glb(caminho):
    """Leitura de conferência (testes): devolve o JSON e a lista de (nome, n_vertices)."""
    with open(caminho, "rb") as fh:
        d = fh.read()
    mag, ver, tot = struct.unpack("<III", d[:12])
    if mag != 0x46546C67 or tot != len(d):
        raise ValueError("GLB inválido")
    n = struct.unpack("<I", d[12:16])[0]
    js = json.loads(d[20:20 + n])
    return js, [(m["name"], js["accessors"][m["primitives"][0]["attributes"]["POSITION"]]["count"]) for m in js["meshes"]]


# ===================================================================== tudo junto
def processar(ficha_ou_caminho, pasta_saida, res_padrao=128, buscar_angulo=10.0, ao_progredir=None):
    if isinstance(ficha_ou_caminho, str):
        with open(ficha_ou_caminho, encoding="utf-8") as fh:
            ficha = json.load(fh)
    else:
        ficha = dict(ficha_ou_caminho)
    robo = _nome(ficha.get("robo") or "robo")
    os.makedirs(pasta_saida, exist_ok=True)
    t0 = time.time()
    pecas = construir_pecas(ficha, res_padrao)
    resumo = dict(robo=robo, nome=ficha.get("nome", robo), quando=time.strftime("%Y-%m-%d %H:%M:%S"), pecas=[], vistas=[])
    for p in pecas:
        m = p["malha"]
        base = os.path.join(pasta_saida, p["nome"])
        m.salvar_obj(base + ".obj")
        with open(base + ".visor.json", "w", encoding="utf-8") as fh:
            d = m.para_visor()
            d.update(cor=p["cor"], camada=p["peca"].get("camada"), pai=p["peca"].get("pai"), junta=p["peca"].get("junta"))
            json.dump(d, fh)
        imp = p["peca"].get("imprimir", True)
        info = dict(nome=p["nome"], camada=p["peca"].get("camada"), cor=p["cor"], segundos=p["segundos"], **m.resumo())
        if imp:
            stl = base + ".stl"
            if isinstance(imp, dict) and float(imp.get("oco", 0)) > 0:
                g = p["grade"]
                esp = float(imp["oco"])
                if esp < 2 * g.passo:
                    info["aviso_oco"] = "parede de %.2f mm é fina demais para a grade (passo %.2f mm): usei %.2f mm" % (esp, g.passo, 2 * g.passo)
                    esp = 2 * g.passo
                g2 = g.copia_vazia()
                g2.valores = M.casca(g.valores, esp)
                mo = M.malha_de_grade(g2, suavizar=2, nome=p["nome"] + "_oco")
                mo.salvar_stl(stl)
                info["stl"] = dict(arquivo=stl, oco_mm=esp, **mo.resumo())
            else:
                m.salvar_stl(stl)
                info["stl"] = dict(arquivo=stl, oco_mm=0, fechada=m.fechada())
        resumo["pecas"].append(info)
        if ao_progredir:
            ao_progredir("peça %s pronta" % p["nome"])
    salvar_glb(os.path.join(pasta_saida, robo + ".glb"), pecas, robo)
    montado = M.Malha(np.concatenate([p["malha"].v for p in pecas]),
                      np.concatenate([p["malha"].f + sum(len(q["malha"].v) for q in pecas[:k]) for k, p in enumerate(pecas)]),
                      cores=np.concatenate([p["malha"].cores for p in pecas]),
                      rotulos=np.concatenate([np.full(len(p["malha"].f), k) for k, p in enumerate(pecas)]), nome=robo)
    montado.salvar_obj(os.path.join(pasta_saida, robo + "_montado.obj"), {k: p["nome"] for k, p in enumerate(pecas)})
    montado.salvar_stl(os.path.join(pasta_saida, robo + "_montado.stl"))
    malhas = [p["malha"] for p in pecas]
    for k, yw in enumerate((0, 35, 90, 180)):
        cv2.imencode(".png", R.imagem(malhas, yw, 12, 640))[1].tofile(os.path.join(pasta_saida, "preview_%d_yaw%d.png" % (k, yw)))
    for v in ficha.get("vistas") or []:
        nome = _nome(v.get("nome") or "vista")
        try:
            img, _ = C.ler_imagem(v["imagem"])
            seg = C.segmentar(img, caixa=v.get("caixa"), ponto=v.get("ponto"))
            nota, sob = R.fidelidade(malhas, seg["mascara"], float(v.get("yaw", 0)), float(v.get("pitch", 0)),
                                     buscar_angulo=float(v.get("buscar_angulo", buscar_angulo)), foco_rel=v.get("foco_rel"))
            lado = np.hstack([img, sob])
            cv2.imencode(".png", lado)[1].tofile(os.path.join(pasta_saida, "vista_%s_sobreposicao.png" % nome))
            cv2.imencode(".png", R.imagem(malhas, nota["yaw"], nota["pitch"], 640))[1].tofile(
                os.path.join(pasta_saida, "vista_%s_replica.png" % nome))
            nota.update(nome=nome, imagem=v["imagem"], confianca_recorte=seg["confianca"])
            resumo["vistas"].append(nota)
        except Exception as ex:
            resumo["vistas"].append(dict(nome=nome, imagem=v.get("imagem"), erro=str(ex)[:300]))
    notas = [x["nota_pct"] for x in resumo["vistas"] if "nota_pct" in x]
    resumo["fidelidade_media_pct"] = round(float(np.mean(notas)), 1) if notas else None
    resumo["segundos"] = round(time.time() - t0, 1)
    with open(os.path.join(pasta_saida, "fidelidade.json"), "w", encoding="utf-8") as fh:
        json.dump(resumo["vistas"], fh, ensure_ascii=False, indent=1)
    with open(os.path.join(pasta_saida, "resumo.json"), "w", encoding="utf-8") as fh:
        json.dump(resumo, fh, ensure_ascii=False, indent=1)
    try:
        from . import aprendizado
        aprendizado.registrar_ficha(resumo, pasta_saida)
    except Exception as ex:                       # o grafo nunca derruba a entrega
        resumo["aviso_grafo"] = str(ex)[:200]
    return resumo


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="SCAN3D: ficha do robô -> peças 3D + fidelidade")
    ap.add_argument("ficha")
    ap.add_argument("saida")
    ap.add_argument("--res", type=int, default=128)
    ap.add_argument("--buscar-angulo", type=float, default=10.0)
    a = ap.parse_args(argv)
    r = processar(a.ficha, a.saida, a.res, a.buscar_angulo, ao_progredir=print)
    print(json.dumps(dict(fidelidade_media_pct=r["fidelidade_media_pct"], vistas=[(v.get("nome"), v.get("nota_pct"), v.get("erro"))
                                                                                   for v in r["vistas"]], segundos=r["segundos"]), ensure_ascii=False))


if __name__ == "__main__":
    main()

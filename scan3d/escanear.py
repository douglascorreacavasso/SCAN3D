# -*- coding: utf-8 -*-
"""SCAN3D — ESCANEAR UM ROBÔ INTEIRO POR VÍDEO (ou pasta de quadros / lista de fotos com ângulos).

Escrito pelo Claude em 17/11/2026 (infraestrutura). Junta tudo:
  rastreio (acha o robô em cada quadro) -> contorno (silhueta e cores) -> escolhe quadros-chave com silhuetas diferentes
  -> estima o ângulo de cada um (vídeo girando: acha a volta completa comparando as silhuetas) -> reconstrução 3D com
  espelho -> camadas de cor -> malha fechada -> STL/OBJ/PLY/DXF/visor.json + quinas em DXF + imagens de conferência
  -> episódio no grafo (aprendizado).
Linha de comando:
  python -X utf8 -m scan3d.escanear <video|pasta> <saida> [--altura-mm 118] [--caixa x,y,w,h] [--volta-graus 360]
"""
import json
import math
import os
import time

import cv2
import numpy as np

from . import contorno as C
from . import linhas as L
from . import modelagem as M
from . import rastreio as RA
from . import reconstrucao as RC
from . import render as R


def _descritor(mk, lado=64):
    ys, xs = np.nonzero(mk)
    if len(xs) == 0:
        return np.zeros((lado, lado), np.uint8)
    rec = mk[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return cv2.resize(rec.astype(np.uint8), (lado, lado), interpolation=cv2.INTER_NEAREST)


def _iou(a, b):
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 0.0


def _aparencia(img, mk, lado=32):
    """Silhueta + tons de cinza dentro dela (a frente com tela escura não se confunde com as costas)."""
    ys, xs = np.nonzero(mk)
    if len(xs) == 0:
        return np.zeros(lado * lado * 2, np.float32)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)[y0:y1, x0:x1].astype(np.float32)
    m = mk[y0:y1, x0:x1].astype(np.float32)
    g = cv2.resize(g * m, (lado, lado), interpolation=cv2.INTER_AREA)
    m = cv2.resize(m, (lado, lado), interpolation=cv2.INTER_AREA)
    g = (g - g.mean()) / (g.std() + 1e-6)
    m = (m - m.mean()) / (m.std() + 1e-6)
    return np.concatenate([g.ravel(), m.ravel()])


def _simetria_imagem(img, mk):
    """Quanto o quadro é simétrico esquerda/direita na SILHUETA e na IMAGEM (tela, olhos): de frente (ou de costas) dá alto;
    de lado, a silhueta pode ser simétrica mas a imagem não (a tela fica de um lado só)."""
    e = L.eixo_de_simetria(mk, max_inclinacao=4, passo=2.0)
    if e.get("x") is None:
        return 0.0
    ys, xs = np.nonzero(mk)
    x = int(round(e["x"]))
    meia = int(min(x - xs.min(), xs.max() - x))
    if meia < 4:
        return 0.0
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)[ys.min():ys.max() + 1, x - meia:x + meia].astype(np.float32)
    f = g[:, ::-1]
    a, b = g - g.mean(), f - f.mean()
    ncc = float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-9))
    return float(e["nota"]) * (0.4 + 0.6 * max(0.0, ncc))


def estimar_volta(mascaras, imagens=None, min_frac=0.3):
    """Em quantos quadros o objeto dá uma volta completa? Procura o quadro (depois de min_frac do vídeo) que mais se
    parece com o primeiro, em silhueta E em aparência (robô simétrico tem a mesma silhueta de frente e de costas, então
    só a silhueta confundiria meia volta com volta inteira). Devolve (quadros_por_volta ou None, nota)."""
    n = len(mascaras)
    if n < 6:
        return None, 0.0
    if imagens is not None:
        d = [_aparencia(i, m) for i, m in zip(imagens, mascaras)]
        sim = np.array([float(np.dot(d[0], x) / (np.linalg.norm(d[0]) * np.linalg.norm(x) + 1e-9)) for x in d])
        limiar = 0.9
    else:
        dd = [_descritor(m) > 0 for m in mascaras]
        sim = np.array([_iou(dd[0], x) for x in dd])
        limiar = 0.85
    ini = max(3, int(min_frac * n))
    if ini >= n:
        return None, 0.0
    k = ini + int(np.argmax(sim[ini:]))
    vale = float(sim[1:k].min()) if k > 1 else 1.0
    if sim[k] > limiar and sim[k] - vale > 0.08:
        return k, float(sim[k])
    return None, float(sim[k])


FUNDO_LISO_AUTO = True   # 06/12: sem caixa dada e fundo liso -> recorte direto por quadro (laço professor/aluno, BMO liso)


def escanear(fonte, pasta_saida, altura_mm=100.0, caixa=None, ponto=None, n_chaves=14, volta_graus=None, pitch=10.0,
             res=128, passo=1, max_quadros=3000, simetria=True, angulos=None, yaw_inicial=None, camera_unica=True, ao_progredir=None, modelo_proxima_vista=None):
    """fonte: vídeo, pasta de quadros ou lista de caminhos. angulos: lista de yaw (graus) por quadro, se já souber.
    volta_graus: quanto o objeto gira do primeiro ao último quadro (None = acha sozinho; se não achar, 360)."""
    t0 = time.time()
    os.makedirs(pasta_saida, exist_ok=True)
    log = (lambda s: ao_progredir(s)) if ao_progredir else (lambda s: None)
    # 1) rastreio
    trilha = RA.rastrear(fonte, caixa=caixa, ponto=ponto, passo=passo, max_quadros=max_quadros)
    log("rastreio: %d quadros" % len(trilha))
    bons = [r for r in trilha if not r["perdido"] and r["confianca"] >= 0.35]
    # (06/12) FUNDO LISO (mesa giratória, foto de estúdio, render): o recorte sozinho acha o objeto em cada quadro. O
    # rastreio se perde em objeto liso (sem textura: a caixa encolhe e corta o objeto), então aqui ele só dá a ordem.
    fundo_liso = False
    if FUNDO_LISO_AUTO and caixa is None and ponto is None:
        q0 = next(iter(RA.quadros(fonte, passo, 1)))[2]
        s0 = C.segmentar(q0)
        fundo_liso = s0["confianca"] >= 0.9 and 0.01 < s0["area_frac"] < 0.8
        if fundo_liso:
            bons = list(trilha)
            log("fundo liso: recorte direto em cada quadro (o rastreio só dá a ordem)")
    if len(bons) < 1:
        raise ValueError("o rastreio perdeu o objeto em todos os quadros")
    # 2) silhueta de cada quadro bom (amostra até 4x o número de chaves, espalhada no tempo)
    alvo = min(len(bons), max(n_chaves * 4, n_chaves))
    idx = np.unique(np.linspace(0, len(bons) - 1, alvo).round().astype(int))
    escolhidos = [bons[i] for i in idx]
    por_quadro = {r["quadro"]: r for r in escolhidos}
    vistas_cand = []
    for i, t, q in RA.quadros(fonte, passo, max_quadros):
        r = por_quadro.get(i)
        if r is None:
            continue
        # (18/11) objeto girando muda de LARGURA, e o rastreio às vezes lê isso como encolher: a caixa do recorte usa o
        # centro do rastreio mas o tamanho do 1º quadro (o maior dos dois) com folga, para não cortar o robô
        x, y, w, h = r["caixa"]
        W0, H0 = trilha[0]["caixa"][2], trilha[0]["caixa"][3]
        cw, ch = 1.3 * max(w, W0), 1.3 * max(h, H0)
        cx0, cy0 = x + w / 2, y + h / 2
        seg = C.segmentar(q) if fundo_liso else C.segmentar(q, caixa=[cx0 - cw / 2, cy0 - ch / 2, cw, ch], auto_caixa=False)
        if seg["area_frac"] <= 0 or seg["confianca"] < 0.05:
            continue
        vistas_cand.append(dict(quadro=i, tempo=t, img=q, seg=seg, trilha=r))
    if not vistas_cand:
        raise ValueError("não consegui recortar o objeto em nenhum quadro")
    # recorte que saiu muito mais baixo ou mais alto que os outros = recorte errado (o robô não muda de altura ao girar)
    alts = np.array([v["seg"]["caixa"][3] for v in vistas_cand], float)
    med = float(np.median(alts))
    bons_rec = [v for v, a in zip(vistas_cand, alts) if 0.8 * med <= a <= 1.2 * med]
    descartados = len(vistas_cand) - len(bons_rec)
    if len(bons_rec) >= max(3, len(vistas_cand) // 3):
        vistas_cand = bons_rec
    log("silhuetas boas: %d (descartei %d com altura fora do normal)" % (len(vistas_cand), descartados))
    log("silhuetas: %d" % len(vistas_cand))
    # 3) ângulos
    n_total = len(trilha)
    if angulos is not None:
        yaw_de = {v["quadro"]: float(angulos[min(len(angulos) - 1, v["quadro"] // max(1, passo))]) for v in vistas_cand}
        fonte_ang = "dados pelo usuário"
    else:
        volta_q, nota_volta = estimar_volta([v["seg"]["mascara"] for v in vistas_cand], [v["img"] for v in vistas_cand])
        if volta_graus is not None:
            graus_por_q = float(volta_graus) / max(1, vistas_cand[-1]["quadro"] - vistas_cand[0]["quadro"])
            fonte_ang = "volta informada (%g graus)" % volta_graus
        elif volta_q is not None:
            graus_por_q = 360.0 / max(1, vistas_cand[volta_q]["quadro"] - vistas_cand[0]["quadro"])
            fonte_ang = "volta achada pelas silhuetas (nota %.2f)" % nota_volta
        else:
            graus_por_q = 360.0 / max(1, vistas_cand[-1]["quadro"] - vistas_cand[0]["quadro"])
            fonte_ang = "sem volta clara: supus 360 graus no vídeo todo"
        yaw_de = {v["quadro"]: (v["quadro"] - vistas_cand[0]["quadro"]) * graus_por_q for v in vistas_cand}
        if simetria and yaw_inicial is None:
            # onde é a FRENTE? o quadro de silhueta mais simétrica (frente ou costas) vira yaw 0
            notas = [(_simetria_imagem(v["img"], v["seg"]["mascara"]), v["quadro"]) for v in vistas_cand[::max(1, len(vistas_cand) // 36)]]
            melhor_sim, q_frente = max(notas)
            if melhor_sim > 0.6:
                desloc = -yaw_de[q_frente]
                yaw_de = {k: a + desloc for k, a in yaw_de.items()}
                fonte_ang += "; frente = quadro %d (silhueta mais simétrica, nota %.2f)" % (q_frente, melhor_sim)
        elif yaw_inicial is not None:
            yaw_de = {k: a + float(yaw_inicial) for k, a in yaw_de.items()}
            fonte_ang += "; ângulo inicial informado (%g graus)" % float(yaw_inicial)
    # 4) quadros-chave: ângulos bem espalhados (um por fatia de 360/n)
    fatias = {}
    angs = [yaw_de[v["quadro"]] for v in vistas_cand]
    ang_min, vao = min(angs), max(angs) - min(angs)
    fatia = max(4.0, min(360.0, vao + 1e-6) / max(1, n_chaves))   # fatias sobre o arco que o vídeo mostrou (meia volta também)
    for v in vistas_cand:
        a = yaw_de[v["quadro"]] % 360
        k = int(((yaw_de[v["quadro"]] - ang_min) % 360) // fatia)
        if k not in fatias or v["seg"]["confianca"] > fatias[k]["seg"]["confianca"]:
            fatias[k] = v
    chaves = [fatias[k] for k in sorted(fatias)]
    vistas = []
    for v in chaves:
        img = v["img"]
        vistas.append(RC.Vista(v["seg"]["mascara"], img, yaw_de[v["quadro"]], pitch, yaw_aproximado=angulos is None,
                               nome="q%05d" % v["quadro"]))
    log("quadros-chave: %d (ângulos: %s)" % (len(vistas), fonte_ang))
    # 5) reconstrução
    malha, rel = RC.reconstruir(vistas, altura_mm=altura_mm, res=res, simetria=simetria, nome="escaneado", ao_progredir=log,
                                camera_unica=camera_unica, modelo_proxima_vista=modelo_proxima_vista)
    rot, nomes = RC.camadas_da_malha(malha)
    malha.rotulos = rot
    saidas = M.exportar_tudo(malha, pasta_saida, "escaneado", nomes_rotulos=nomes)
    q = L.quinas(malha, 40)
    L.salvar_dxf_linhas(os.path.join(pasta_saida, "escaneado_quinas.dxf"), q)
    mev = RC.malha_evidencia(malha)
    for k, yw in enumerate((0, 45, 90, 180)):
        cv2.imencode(".png", np.hstack([R.imagem(malha, yw, 12, 560), R.imagem(mev, yw, 12, 560)]))[1].tofile(
            os.path.join(pasta_saida, "preview_yaw%d.png" % yw))
    # conferência quadro-chave a quadro-chave: foto | silhueta (verde foto, vermelho réplica)
    conf = []
    for v, vc in zip(vistas[:8], chaves[:8]):
        n, sob = R.fidelidade(malha, v.mascara, v.yaw, v.pitch, buscar_angulo=8)
        n["quadro"] = vc["quadro"]
        conf.append(n)
        h = 260
        a = cv2.resize(vc["img"], (int(vc["img"].shape[1] * h / vc["img"].shape[0]), h))
        b = cv2.resize(sob, (int(sob.shape[1] * h / sob.shape[0]), h))
        cv2.imencode(".jpg", np.hstack([a, b]))[1].tofile(os.path.join(pasta_saida, "conferencia_q%05d.jpg" % vc["quadro"]))
    rel.update(fonte=str(fonte) if not isinstance(fonte, (list, tuple)) else "lista de %d quadros" % len(fonte),
               quadros_rastreados=n_total, quadros_bons=len(bons), angulos=fonte_ang,
               quadros_chave=[dict(quadro=c["quadro"], yaw=round(v.yaw, 1), confianca_recorte=c["seg"]["confianca"]) for c, v in zip(chaves, vistas)],
               fidelidade_quadros_chave=conf,
               fidelidade_media_pct=round(float(np.mean([c["nota_pct"] for c in conf])), 1) if conf else None,
               camadas=list(nomes.values()), quinas=int(len(q)), arquivos=saidas, segundos_total=round(time.time() - t0, 1))
    contrato = contrato_geometria(rel, "escaneado", os.path.join(pasta_saida, "escaneado.stl"))
    with open(os.path.join(pasta_saida, "contrato_geometria.json"), "w", encoding="utf-8") as fh:
        json.dump(contrato, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(pasta_saida, "relatorio_escaneamento.json"), "w", encoding="utf-8") as fh:
        json.dump(rel, fh, ensure_ascii=False, indent=1, default=str)
    with open(os.path.join(pasta_saida, "rastreio.json"), "w", encoding="utf-8") as fh:
        json.dump(trilha, fh)
    try:
        from . import aprendizado
        aprendizado.registrar_escaneamento(rel, pasta_saida)
    except Exception as ex:
        rel["aviso_grafo"] = str(ex)[:200]
    return malha, rel


def contrato_geometria(rel, componente, arquivo):
    """Saída estruturada para outros programas (GEOMETRA/ROBOFICINA/Mesa 3D), no espírito da análise do doug de 17/11:
    o que foi medido, com que incerteza, de onde veio a evidência e o que é observado/inferido/desconhecido.
    Versão 1.0 do contrato SCAN3D (não é o GEP; o GEP guarda o aprendizado)."""
    import hashlib
    sha = hashlib.sha256(open(arquivo, "rb").read()).hexdigest() if os.path.isfile(arquivo) else None
    md = rel.get("medidas") or {}
    return dict(versao_contrato="scan3d_geometria_1.0", objeto=componente, componente=componente, tipo="malha_fechada",
                sistema_coordenadas="objeto_local: mm, X direita, Y cima, Z frente; origem no meio da caixa",
                medidas=dict(largura=dict(valor=md.get("largura_mm"), incerteza=md.get("largura_incerteza_mm"), unidade="mm", estado="medido"),
                             altura=dict(valor=md.get("altura_mm"), referencia=md.get("altura_referencia_mm"), unidade="mm", estado="escala informada"),
                             profundidade=dict(valor=md.get("profundidade_mm"), incerteza=md.get("profundidade_incerteza_mm"), unidade="mm", estado="medido")),
                evidencia_superficie=rel.get("evidencia"), origem="reconstrucao_multivista" if len(rel.get("quadros_chave") or []) > 1 else "uma_vista_inflada",
                evidencia_quadros=["quadro_%05d" % q["quadro"] for q in rel.get("quadros_chave") or []],
                angulos=rel.get("angulos"), fidelidade_silhueta_pct=rel.get("fidelidade_media_pct"),
                arquivo=arquivo, sha256=sha, interior="desconhecido (câmera não vê dentro)")


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="SCAN3D: escanear um robô por vídeo")
    ap.add_argument("fonte")
    ap.add_argument("saida")
    ap.add_argument("--altura-mm", type=float, default=100.0)
    ap.add_argument("--caixa", default=None, help="x,y,w,h no primeiro quadro")
    ap.add_argument("--chaves", type=int, default=14)
    ap.add_argument("--volta-graus", type=float, default=None)
    ap.add_argument("--pitch", type=float, default=10.0)
    ap.add_argument("--res", type=int, default=128)
    ap.add_argument("--passo", type=int, default=1)
    ap.add_argument("--proxima-vista-modelo", help="JSON de treino experimental; não aciona a câmera")
    ap.add_argument("--angulos-json", help="Lista JSON de azimutes medidos por quadro amostrado")
    ap.add_argument("--sem-simetria", action="store_true")
    a = ap.parse_args(argv)
    cx = [float(v) for v in a.caixa.split(",")] if a.caixa else None
    ang = None
    if a.angulos_json:
        import math
        with open(a.angulos_json, encoding="utf-8") as f:
            ang = json.load(f)
        if not isinstance(ang, list) or not 2 <= len(ang) <= 100000 or not all(type(v) in (float,int) and math.isfinite(v) and abs(v)<=36000 for v in ang):
            ap.error("--angulos-json exige lista de azimutes finitos (2 a 100000).")
    if a.proxima_vista_modelo and (ang is None or not a.sem_simetria or abs(a.pitch)>.5):
        ap.error("Para o laboratório use ângulos medidos, --sem-simetria e --pitch 0.")
    _, rel = escanear(a.fonte, a.saida, a.altura_mm, cx, None, a.chaves, a.volta_graus, a.pitch, a.res, a.passo,
                      ao_progredir=print, angulos=ang, simetria=not a.sem_simetria, modelo_proxima_vista=a.proxima_vista_modelo)
    print(json.dumps(dict(fidelidade_media_pct=rel["fidelidade_media_pct"], angulos=rel["angulos"], malha=rel["malha"],
                          segundos=rel["segundos_total"]), ensure_ascii=False))


if __name__ == "__main__":
    main()

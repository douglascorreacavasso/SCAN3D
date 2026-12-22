# -*- coding: utf-8 -*-
"""SCAN3D — camada de aprendizado no formato do cérebro (contrato GEP V1, FORJA\\CONTRATO_GRAFO_PROGRAMAS\\gep.py).

Escrito pelo Claude em 17/11/2026 (infraestrutura). Arquivo: E:\\NERAEL_GEP\\scan3d.gep.sqlite.
- cada escaneamento / ficha / rodada de críticos = episódio (entrada, arquivo de saída, nós usados);
- nós: robô, vista (ângulo), método (casca visual, espelho, inflar), erro (faltou, sobrou, cor);
- variáveis: resolução, nota de fidelidade, segundos;
- feedback do doug: o aval da galeria do CIS (aprendizado\\aval_doug.jsonl, trabalhos "_robos3d/...") vira nota do episódio.
O grafo nunca derruba o programa: se falhar, o resultado sai igual e o erro vai para o relatório.
"""
import json
import os
import sys

FORJA_GEP = r"C:\Users\Douglas\Downloads\ARCH-NEURAL 3D-MNLS v3\FORJA\CONTRATO_GRAFO_PROGRAMAS"
ARQ = os.environ.get("SCAN3D_GEP", r"E:\NERAEL_GEP\scan3d.gep.sqlite")
AVAL_CIS = [r"E:\CIS_TESTE_DESAFIOS\aprendizado\aval_doug.jsonl", r"C:\Users\Douglas\Downloads\CIS - Clone Imagem Site\aprendizado\aval_doug.jsonl"]


def _gep():
    if FORJA_GEP not in sys.path:
        sys.path.append(FORJA_GEP)
    from gep import GEP
    return GEP("scan3d", ARQ, versao_programa="1.0", autor="programa")


def registrar_ficha(resumo, pasta):
    g = _gep()
    try:
        with g.lote():
            robo = g.no("robo_" + resumo["robo"], ("robô %s" % resumo.get("nome", resumo["robo"]))[:300], tipo="entidade", camada="robos")
            nos = [robo, g.no("metodo_ficha", "réplica por ficha de peças (motor de campos de distância)", tipo="procedimento", camada="metodos")]
            for p in resumo["pecas"][:60]:
                n = g.no("peca_%s_%s" % (resumo["robo"], p["nome"]), ("peça %s (%s)" % (p["nome"], p.get("camada") or ""))[:300],
                         tipo="entidade", camada="pecas", fatos=dict(tamanho_mm=p.get("tamanho_mm"), fechada=p.get("fechada")))
                g.aresta(n, robo, "parte_de", 1.0)
                nos.append(n)
            for v in resumo["vistas"]:
                if "nota_pct" in v:
                    nv = g.no("vista_%s_%s" % (resumo["robo"], v["nome"]), "vista %s do %s" % (v["nome"], resumo["robo"]), tipo="entidade", camada="vistas",
                              fatos=dict(imagem=v.get("imagem")))
                    nos.append(nv)
                    g.variavel("fidelidade_%s_%s" % (resumo["robo"], v["nome"]), v["nota_pct"], 0, 100, "%", de=nv)
                    for erro, chave in (("faltou", "faltou_pct"), ("sobrou", "sobrou_pct")):
                        if v.get(chave, 0) > 8:
                            ne = g.no("erro_" + erro, "erro de réplica: %s volume na silhueta" % erro, tipo="padrao", camada="erros")
                            g.aresta(nv, ne, "causa", min(1.0, v[chave] / 50.0))
            ep = g.episodio(entrada="ficha %s (%d peças, fidelidade média %s%%)" % (resumo["robo"], len(resumo["pecas"]), resumo.get("fidelidade_media_pct")),
                            saida_arquivo=os.path.join(pasta, "resumo.json"), nos=nos)
            if resumo.get("fidelidade_media_pct") is not None:
                g.feedback(ep, nota=max(0.0, min(1.0, resumo["fidelidade_media_pct"] / 100.0)),
                           texto="nota automática de silhueta (não é aval do doug)", origem="simulacao_propria")
        return ep
    finally:
        g.fechar()


def registrar_escaneamento(rel, pasta):
    g = _gep()
    try:
        with g.lote():
            nos = [g.no("metodo_casca_visual", "escultura por silhuetas (casca visual)", tipo="procedimento", camada="metodos")]
            if rel.get("vistas_virtuais_espelho"):
                nos.append(g.no("metodo_espelho", "vistas virtuais espelhadas (simetria esquerda/direita)", tipo="procedimento", camada="metodos"))
            if rel.get("inflado"):
                nos.append(g.no("metodo_inflar", "inflar a silhueta (uma foto só)", tipo="procedimento", camada="metodos"))
            nos.append(g.no("angulos_" + ("dados" if "usuário" in str(rel.get("angulos")) else "estimados"), "ângulos %s" % rel.get("angulos"), tipo="estado", camada="angulos"))
            g.variavel("res_escaneamento", int(max(rel.get("res") or [0])), 24, 256, "voxels")
            ep = g.episodio(entrada=("escaneamento %s: %s quadros-chave, fidelidade %s%%" % (rel.get("fonte"), len(rel.get("quadros_chave") or []),
                                                                                           rel.get("fidelidade_media_pct")))[:600],
                            saida_arquivo=os.path.join(pasta, "relatorio_escaneamento.json"), nos=nos)
            if rel.get("fidelidade_media_pct") is not None:
                g.feedback(ep, nota=max(0.0, min(1.0, rel["fidelidade_media_pct"] / 100.0)), texto="nota automática de silhueta", origem="simulacao_propria")
        return ep
    finally:
        g.fechar()


def registrar_rodada(nome, nota, criticas, arquivo=None, origem="simulacao_propria"):
    """Rodada do laço de críticos (motor do VID&A): nota 0..1 e as frases dos críticos viram episódio + padrões de erro."""
    g = _gep()
    try:
        with g.lote():
            nos = [g.no("laco_criticos", "laço de críticos automáticos (refaz e só guarda o que sobe)", tipo="procedimento", camada="metodos")]
            for c in (criticas or [])[:20]:
                n = g.no("critico_" + str(c.get("nome", "x")), ("crítico %s" % c.get("nome"))[:300], tipo="regra", camada="criticos")
                nos.append(n)
            ep = g.episodio(entrada=("rodada %s nota %.3f" % (nome, nota))[:600], saida_arquivo=arquivo if arquivo and os.path.exists(arquivo) else None, nos=nos)
            g.feedback(ep, nota=max(0.0, min(1.0, float(nota))), texto="; ".join(str(c.get("frase", ""))[:80] for c in (criticas or [])[:5])[:600], origem=origem)
        return ep
    finally:
        g.fechar()


def aval_do_doug():
    """Avals do doug na galeria do CIS para os trabalhos do SCAN3D (trabalho começa com '_robos3d/'). Vale o último."""
    out = {}
    for arq in AVAL_CIS:
        if not os.path.isfile(arq):
            continue
        for ln in open(arq, encoding="utf-8"):
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            t = str(r.get("trabalho") or "")
            if t.startswith("_robos3d/") and (t not in out or r.get("quando", "") >= out[t].get("quando", "")):
                out[t] = r
    return out


def aprender_do_aval():
    """Passa o aval do doug para o grafo (origem douglas_feedback). Idempotente: usa o 'quando' como marca."""
    avs = aval_do_doug()
    if not avs:
        return 0
    g = _gep()
    n = 0
    try:
        for t, r in avs.items():
            marca = "aval_%s_%s" % (t.replace("/", "_"), r.get("quando", ""))
            if g.con.execute("SELECT 1 FROM gep_nos WHERE id=?", ("scan3d:" + __import__("gep")._slug(marca),)).fetchone():
                continue
            nm = g.no(marca, ("aval do doug: %s" % t)[:300], tipo="estado", camada="avaliacoes", origem="douglas_feedback",
                      fatos=dict(veredito=r.get("veredito"), etiquetas=r.get("etiquetas"), nota=(r.get("nota") or "")[:400]))
            nos = [nm]
            for e in r.get("etiquetas") or []:
                ne = g.no("erro_" + e, "erro de réplica: %s" % e, tipo="padrao", camada="erros", origem="douglas_feedback")
                g.aresta(nm, ne, "causa", 0.5, origem="douglas_feedback")
                nos.append(ne)
            ep = g.episodio(entrada=("aval %s: %s" % (t, r.get("veredito")))[:600], nos=nos, origem="douglas_feedback")
            g.feedback(ep, nota={"aprovado": 1.0, "reprovado": 0.0}.get(r.get("veredito"), 0.5), texto=(r.get("nota") or "")[:600])
            n += 1
    finally:
        g.fechar()
    return n


def registrar_prova_proxima_vista(ganho_aprendido, ganho_uniforme):
    """Espelha só a prova medida no GEP; sugestão ou uso não aumenta confiança."""
    import math
    if not all(math.isfinite(v) and -1 <= v <= 1 for v in (ganho_aprendido, ganho_uniforme)):
        raise ValueError("Use ganhos medidos de IoU, entre -1 e 1.")
    g = _gep()
    try:
        with g.lote():
            motor = g.no("proxima_vista_lab", "Recomendação laboratorial de azimute", tipo="procedimento", camada="metodos")
            metrica = g.no("proxima_vista_delta_iou", "Delta de IoU em pares reservados", tipo="estado", camada="avaliacoes")
            g.aresta(motor, metrica, "medido_em", 1.0)
            g.variavel("proxima_vista_delta_iou", ganho_aprendido, -1, 1, "IoU", de=metrica)
            return g.episodio(entrada=("Prova de vista medida: aprendizado %.6f / lacuna angular %.6f" %
                               (ganho_aprendido, ganho_uniforme)), nos=[motor, metrica], origem="simulacao_propria")
    finally:
        g.fechar()

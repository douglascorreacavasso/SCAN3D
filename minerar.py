# -*- coding: utf-8 -*-
"""SCAN3D — MINERAR regras, fórmulas e receitas das próprias atividades e guardar no grafo (contrato GEP V1).

Escrito pelo Claude em 18/11/2026 (regra do doug: todo programa minera regras, fórmulas e receitas do que faz, dos
ajustes e dos testes, e guarda no próprio grafo para entrar no Nerael de uma vez depois).
Fontes:
  1. o laço de críticos (DADOS\\laco\\historico.jsonl): parâmetros x nota -> RECEITA (melhor conjunto) e REGRAS
     ("subir X sobe/desce a nota", por correlação, só com 8+ ciclos) e FÓRMULA (reta nota ~ parâmetro);
  2. os testes de estresse (relatórios estresse_200*.json): taxa de acerto por situação -> REGRAS ("contorno em fundo
     de textura: 80% -> use caixa");
  3. os escaneamentos e réplicas feitos (SAIDA\\**\\relatorio_escaneamento.json): RECEITA do caminho que funcionou;
  4. as fórmulas que o próprio código usa (origem claude_infraestrutura — não é descoberta do programa).
Idempotente: nó com o mesmo nome é reaproveitado; fatos novos entram como variável com histórico.
"""
import glob
import json
import math
import os

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
PROGRAMA = os.path.dirname(AQUI)
LACO = os.path.join(PROGRAMA, "DADOS", "laco", "historico.jsonl")
RELATORIOS = r"C:\Users\Douglas\Downloads\RELATORIOS_SAIDA_CLAUDE_douglas.cavasso\17NOV_scan3d_visao_modelagem"

FORMULAS_DO_CODIGO = [
    ("profundidade_pelo_lado", "profundidade D = (largura vista no ângulo θ − largura de frente · cos θ) / sen θ", "reconstrucao"),
    ("foco_pelos_pontos_de_fuga", "foco² = −(v1 − centro)·(v2 − centro), com v1 e v2 pontos de fuga de eixos perpendiculares", "linhas"),
    ("inclinacao_do_circulo", "inclinação de um círculo visto de lado = arccos(eixo menor / eixo maior)", "linhas"),
    ("incerteza_da_medida", "incerteza = √((passo da grade / 2)² + (erro da silhueta · tamanho / 2)²)", "reconstrucao"),
    ("perspectiva_fator", "tamanho na foto = escala · D / (D − profundidade do ponto), com D = foco / escala", "reconstrucao"),
    ("oco_por_campo", "parede oca = max(d, −(d + espessura)) sobre o campo de distância d", "modelagem"),
    ("juntar_suave", "junção suave: h = clamp(0,5 + 0,5(b − a)/k); d = b(1 − h) + a·h − k·h(1 − h)", "modelagem"),
    ("iou_silhueta", "nota de fidelidade = área(réplica ∩ foto) / área(réplica ∪ foto)", "render"),
]

RECEITAS_DO_CODIGO = [
    ("escanear_video", ["rastrear o robô quadro a quadro", "recortar com a caixa do 1º quadro e folga (o giro não é encolher)",
                        "descartar recorte de altura fora do normal", "achar a volta por aparência + silhueta",
                        "achar a frente pela simetria da imagem", "câmera única para todos os quadros",
                        "esculpir pelas silhuetas + vistas espelhadas", "malha fechada + camadas de cor + evidência"]),
    ("foto_para_3d", ["recortar (caixa ou clique se o fundo for bagunçado)", "vista + vista espelhada", "inflar se só há um ângulo",
                      "esculpir", "pintar com a cor da foto que vê de frente", "marcar observado/inferido/desconhecido"]),
    ("peca_para_imprimir", ["receita de formas (campo de distância)", "oco com parede ≥ 2 voxels", "malha fechada",
                            "Blender: remesh + suavizar + reduzir", "conferir arestas soltas e buracos", "STL"]),
]


def _gep():
    from .aprendizado import _gep as g
    return g()


def _pearson(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 3 or x.std() < 1e-9 or y.std() < 1e-9:
        return 0.0
    return float(np.corrcoef(x, y)[0, 1])


def minerar(caminho_laco=LACO, pasta_relatorios=RELATORIOS):
    g = _gep()
    resumo = dict(regras=0, formulas=0, receitas=0)
    try:
        with g.lote():
            raiz = g.no("conhecimento_scan3d", "conhecimento minerado do SCAN3D (regras, fórmulas, receitas)", tipo="conceito", camada="conhecimento")
            # 4) fórmulas do código
            for nome, texto, modulo in FORMULAS_DO_CODIGO:
                n = g.no("formula_" + nome, texto, tipo="regra", camada="formulas", fatos=dict(tipo="formula", modulo=modulo),
                         origem="claude_infraestrutura")
                g.aresta(n, raiz, "parte_de", 1.0, origem="claude_infraestrutura")
                resumo["formulas"] += 1
            # receitas do código (caminhos que funcionaram nos testes)
            for nome, passos in RECEITAS_DO_CODIGO:
                r = g.no("receita_" + nome, "receita: " + nome.replace("_", " "), tipo="receita", camada="receitas",
                         fatos=dict(passos=passos), origem="claude_infraestrutura")
                g.aresta(r, raiz, "parte_de", 1.0, origem="claude_infraestrutura")
                ant = None
                for i, p in enumerate(passos):
                    pn = g.no("passo_%s_%d" % (nome, i + 1), p[:300], tipo="procedimento", camada="receitas", origem="claude_infraestrutura")
                    g.aresta(pn, r, "parte_de", 1.0, origem="claude_infraestrutura")
                    if ant:
                        g.aresta(ant, pn, "antes_de", 1.0, origem="claude_infraestrutura")
                    ant = pn
                resumo["receitas"] += 1
            # 1) laço de críticos
            linhas = []
            if os.path.isfile(caminho_laco):
                for ln in open(caminho_laco, encoding="utf-8"):
                    try:
                        linhas.append(json.loads(ln))
                    except ValueError:
                        pass
            linhas = [l for l in linhas if isinstance(l.get("params"), dict) and isinstance(l.get("nota"), (int, float))]
            if linhas:
                melhor = max(linhas, key=lambda l: l["nota"])
                r = g.no("receita_parametros_melhores", "receita: parâmetros da reconstrução com a melhor nota da banca de críticos",
                         tipo="receita", camada="receitas", fatos=dict(params=melhor["params"], nota=melhor["nota"], ciclo=melhor.get("ciclo")),
                         origem="simulacao_propria")
                g.aresta(r, raiz, "parte_de", 1.0, origem="simulacao_propria")
                g.variavel("nota_banca_melhor", float(melhor["nota"]), 0, 1, "", de=r, origem="simulacao_propria")
                resumo["receitas"] += 1
                if len(linhas) >= 8:
                    notas = [l["nota"] for l in linhas]
                    for k in sorted({k for l in linhas for k in l["params"]}):
                        xs = [float(l["params"].get(k, 0)) for l in linhas]
                        c = _pearson(xs, notas)
                        if abs(c) >= 0.35:
                            a, b = np.polyfit(xs, notas, 1)
                            texto = "%s: %s a nota da banca (correlação %.2f em %d ciclos); reta nota ≈ %.4f·%s + %.3f" % (
                                k, "subir sobe" if c > 0 else "subir desce", c, len(linhas), a, k, b)
                            n = g.no("regra_param_" + k, texto[:600], tipo="regra", camada="regras",
                                     fatos=dict(tipo="regra+formula", correlacao=round(c, 3), inclinacao=float(a), intercepto=float(b), ciclos=len(linhas)),
                                     origem="simulacao_propria")
                            g.aresta(n, raiz, "parte_de", 1.0, origem="simulacao_propria")
                            resumo["regras"] += 1
            # 2) testes de estresse
            for arq in sorted(glob.glob(os.path.join(pasta_relatorios, "estresse_200*.json"))):
                try:
                    d = json.load(open(arq, encoding="utf-8"))
                except ValueError:
                    continue
                por = {}
                for c in d.get("casos", []):
                    chave = _situacao(c)
                    a = por.setdefault(chave, [0, 0])
                    a[0] += bool(c.get("passou"))
                    a[1] += 1
                for chave, (ok, tot) in por.items():
                    if tot < 2:
                        continue
                    taxa = ok / tot
                    conselho = _conselho(chave, taxa)
                    texto = "%s: acerta %d de %d (%.0f%%)%s" % (chave, ok, tot, 100 * taxa, (" — " + conselho) if conselho else "")
                    n = g.no("regra_teste_" + chave.replace(" ", "_").replace("=", "_"), texto[:600], tipo="regra", camada="regras",
                             fatos=dict(tipo="regra", acertos=ok, total=tot, fonte=os.path.basename(arq)), origem="simulacao_propria")
                    g.variavel("taxa_" + chave.replace(" ", "_").replace("=", "_"), round(taxa, 3), 0, 1, "", de=n, origem="simulacao_propria")
                    g.aresta(n, raiz, "parte_de", 1.0, origem="simulacao_propria")
                    resumo["regras"] += 1
            # 3) escaneamentos feitos
            for rel_arq in glob.glob(os.path.join(PROGRAMA, "SAIDA", "**", "relatorio_escaneamento.json"), recursive=True)[:500]:
                try:
                    rel = json.load(open(rel_arq, encoding="utf-8"))
                except ValueError:
                    continue
                f = rel.get("fidelidade_media_pct")
                if f is None:
                    continue
                g.variavel("fidelidade_escaneamentos", float(f), 0, 100, "%", origem="uso_programa")
        return resumo
    finally:
        g.fechar()


def _situacao(c):
    grupo = c.get("grupo", "?")
    nome = c.get("caso", "")
    if grupo in ("rastreio", "contorno"):
        fundo = nome.split("fundo=")[1].split()[0] if "fundo=" in nome else "?"
        return "%s fundo=%s" % (grupo, fundo)
    if grupo == "reconstrucao":
        return "reconstrucao %s" % (nome.split()[1] + "_fotos" if len(nome.split()) > 1 else "?")
    if grupo == "escanear":
        return "escanear %s" % ("volta_inteira" if "volta inteira" in nome else "arco_curto")
    return grupo


def _conselho(chave, taxa):
    if taxa >= 0.95:
        return "pode usar sozinho"
    if chave.startswith("contorno fundo=textura"):
        return "use caixa ou clique no objeto"
    if chave.startswith("rastreio fundo=textura"):
        return "confira a caixa nos primeiros quadros"
    if chave.startswith("escanear arco_curto"):
        return "grave o robô girando a volta inteira; com só a frente, as costas ficam desconhecidas"
    if chave.startswith("reconstrucao 1_fotos"):
        return "com 1 foto a profundidade é chute: mande foto de lado"
    return "precisa de conferência"


if __name__ == "__main__":
    print(minerar())

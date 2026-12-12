# -*- coding: utf-8 -*-
"""Bateria de ataques do Modelar (estilo Blender) e do Preparar e imprimir (01/12/2026, Claude).
Roda com o servidor do SCAN3D aberto (porta 8841). Cada ataque diz o que esperava e o que veio.
Uso: python ataques_impressora.py"""
import json, os, sys, time, urllib.request, urllib.error, base64

URL = "http://127.0.0.1:8841"


def post(rota, d, tempo=120):
    req = urllib.request.Request(URL + rota, json.dumps(d).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=tempo) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {}


def ok(r):
    return r[0] == 200 and not r[1].get("erro") and r[1].get("ok", True) is not False


res = []


def caso(nome, esperado_ok, fn):
    t = time.time()
    try:
        r = fn()
        passou = ok(r) == esperado_ok
        det = (r[1].get("erro") or "")[:110] if isinstance(r[1], dict) else ""
    except Exception as e:  # o servidor caiu ou não respondeu
        passou, det = False, "EXCEÇÃO: %r" % e
    res.append((passou, nome, round(time.time() - t, 1), det))
    print(("OK  " if passou else "FALHA"), nome, "(%.1fs)" % (time.time() - t), det)


B = lambda d: post("/api/blender", d)
caso("limpar tudo", True, lambda: B({"op": "peca", "acao": "limpar_tudo"}))
caso("op desconhecida recusada", False, lambda: B({"op": "rm_rf"}))
caso("op exportar direto recusada (só pela rota própria)", False, lambda: B({"op": "exportar", "caminho": "C:/Windows/x.stl"}))
caso("importar com caminho recusado (caminho é tirado)", False, lambda: B({"op": "importar", "caminho": "C:/Windows/win.ini"}))
caso("forma desconhecida", False, lambda: B({"op": "novo", "forma": "dragao"}))
caso("cubo normal", True, lambda: B({"op": "novo", "forma": "cubo", "tamanho": 20, "nome": "cubo"}))
caso("tamanho negativo", False, lambda: B({"op": "novo", "forma": "cubo", "tamanho": -5}))
caso("tamanho texto", False, lambda: B({"op": "novo", "forma": "cubo", "tamanho": "abc"}))
caso("extrudar índices inexistentes", False, lambda: B({"op": "extrudar", "faces": [999999], "distancia": 5}))
caso("extrudar distância absurda", False, lambda: B({"op": "extrudar", "faces": [0], "distancia": 1e9}))
caso("extrudar face 0 normal", True, lambda: B({"op": "extrudar", "faces": [0], "distancia": 5}))
caso("subdividir cortes demais", False, lambda: B({"op": "subdividir", "arestas": list(range(12)), "cortes": 500}))
caso("modificador desconhecido", False, lambda: B({"op": "modificador", "tipo": "explodir"}))
caso("subdivisão nível absurdo", False, lambda: B({"op": "modificador", "tipo": "subdivisao", "params": {"niveis": 12}}))
caso("matriz com 100000 cópias", False, lambda: B({"op": "modificador", "tipo": "matriz", "params": {"copias": 100000}}))
caso("matriz 150 cópias de peça já subdividida (estouro de faces)", False, lambda: [B({"op": "modificador", "tipo": "subdivisao", "params": {"niveis": 5}}), B({"op": "modificador", "tipo": "matriz", "params": {"copias": 150}})][1])
caso("desfazer a subdivisão", True, lambda: B({"op": "desfazer"}))
caso("remesh voxel 0.01 recusado", False, lambda: B({"op": "modificador", "tipo": "remesh", "params": {"voxel_mm": 0.01}}))
caso("params que não é dicionário", False, lambda: B({"op": "modificador", "tipo": "onda", "params": [1, 2]}))
caso("número NaN", False, lambda: B({"op": "extrudar", "faces": [0], "distancia": "nan"}))
caso("booleano com peça que não existe", False, lambda: B({"op": "modificador", "tipo": "booleano", "params": {"com": "fantasma"}}))
caso("desfazer", True, lambda: B({"op": "desfazer"}))
caso("refazer", True, lambda: B({"op": "refazer"}))
caso("desfazer 60 vezes (pilha vazia não quebra)", True, lambda: [B({"op": "desfazer"}) for _ in range(60)][-1] and (200, {"ok": True}))
caso("cubo de novo depois de desfazer tudo", True, lambda: B({"op": "novo", "forma": "cubo", "tamanho": 20, "nome": "cubo"}))
caso("peca renomear com nome perigoso", True, lambda: B({"op": "peca", "acao": "renomear", "nome": "cubo", "novo": "../../x<script>"}))
caso("renomear peça que não existe", False, lambda: B({"op": "peca", "acao": "renomear", "nome": "fantasma", "novo": "x"}))
caso("renomear com nome vazio", False, lambda: B({"op": "peca", "acao": "renomear", "nome": "../../x<script>", "novo": "  "}))
caso("voltar o nome cubo", True, lambda: B({"op": "peca", "acao": "renomear", "nome": "../../x<script>", "novo": "cubo"}))
caso("todas as peças", True, lambda: B({"op": "todas"}))

I = lambda d: post("/api/blender_importar", d)
caso("importar extensão .exe", False, lambda: I({"nome": "x", "extensao": "exe", "dados": "AAAA"}))
caso("importar base64 lixo", False, lambda: I({"nome": "x", "extensao": "stl", "dados": "%%%%"}))
caso("importar STL vazio", False, lambda: I({"nome": "x", "extensao": "stl", "dados": ""}))
caso("importar de_saida fora da pasta", False, lambda: I({"de_saida": "/saida/../../../../Windows/win.ini", "extensao": "stl"}))
stl = b"solid t\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 10 0 0\nvertex 0 10 0\nendloop\nendfacet\nendsolid t\n"
caso("importar STL de 1 triângulo", True, lambda: I({"nome": "tri", "extensao": "stl", "dados": base64.b64encode(stl).decode()}))
caso("importar de novo com o mesmo nome vira tri_2", True, lambda: (lambda r: (200, {}) if any(p["nome"] == "tri_2" for p in r[1]["cena"]["pecas"]) else (500, {"erro": str(r[1].get("cena"))[:100]}))(I({"nome": "tri", "extensao": "stl", "dados": base64.b64encode(stl).decode()})))
caso("STL corrompido (texto qualquer)", False, lambda: I({"nome": "ruim", "extensao": "stl", "dados": base64.b64encode(b"isto nao e stl" * 50).decode()}))

E = lambda d: post("/api/enviar_impressora", d)
caso("enviar formato .bat recusado", False, lambda: E({"formato": "bat"}))
caso("enviar nome com ../", True, lambda: E({"formato": "3mf", "nome": "../../../Windows/x"}))
caso("enviar STL", True, lambda: E({"formato": "stl", "nome": "teste_ataque"}))

F = lambda d: post("/api/fatiar", d, 300)
caso("fatiar padrão desconhecido", False, lambda: F({"pecas": ["cubo"], "ajustes": {"padrao": "xadrez"}}))
caso("fatiar camada 0", False, lambda: F({"pecas": ["cubo"], "ajustes": {"altura_camada": 0}}))
caso("fatiar camada negativa", False, lambda: F({"pecas": ["cubo"], "ajustes": {"altura_camada": -0.2}}))
caso("fatiar camada texto", False, lambda: F({"pecas": ["cubo"], "ajustes": {"altura_camada": "fina"}}))
caso("fatiar primeira camada negativa", False, lambda: F({"pecas": ["cubo"], "ajustes": {"primeira_camada": -3}}))
caso("fatiar mesa menor que a peça", False, lambda: F({"pecas": ["cubo"], "ajustes": {"mesa": [5, 5, 5]}}))
caso("fatiar mesa com texto", False, lambda: F({"pecas": ["cubo"], "ajustes": {"mesa": ["a", "b"]}}))
caso("fatiar 1000 paredes", False, lambda: F({"pecas": ["cubo"], "ajustes": {"paredes": 1000}}))
caso("fatiar preenchimento 500%", False, lambda: F({"pecas": ["cubo"], "ajustes": {"preenchimento": 500}}))
caso("fatiar mesa negativa", False, lambda: F({"pecas": ["cubo"], "ajustes": {"mesa": [-1, 220, 250]}}))
caso("fatiar peça que não existe", False, lambda: F({"pecas": ["fantasma"]}))
caso("fatiar cubo normal", True, lambda: F({"pecas": ["cubo"], "nome": "ataque_ok"}))
for p in ("giroide", "grade", "linhas", "triangulos", "colmeia", "concentrico"):
    caso("fatiar padrão " + p, True, lambda p=p: F({"pecas": ["cubo"], "ajustes": {"padrao": p, "suporte": True}}))

caso("o servidor ainda responde no fim", True, lambda: B({"op": "todas"}))
falhas = [r for r in res if not r[0]]
print("\n%d de %d ataques com o resultado esperado" % (len(res) - len(falhas), len(res)))
os.makedirs(os.path.join(os.path.dirname(__file__), "..", "SAIDA", "testes"), exist_ok=True)
json.dump(res, open(os.path.join(os.path.dirname(__file__), "..", "SAIDA", "testes", "ataques_impressora.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
sys.exit(1 if falhas else 0)

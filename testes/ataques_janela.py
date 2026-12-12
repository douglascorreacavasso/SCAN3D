# -*- coding: utf-8 -*-
"""SCAN3D — ataques contra o servidor da janela (precisa dele aberto na porta 8841). Claude, 18/11/2026."""
import json
import socket
import sys
import threading
import urllib.error
import urllib.request

URL = "http://127.0.0.1:8841"
res = []


def req(caminho, corpo=None, metodo=None, cab=None):
    dados = corpo if isinstance(corpo, (bytes, type(None))) else json.dumps(corpo).encode("utf-8")
    r = urllib.request.Request(URL + caminho, data=dados, method=metodo or ("POST" if dados is not None else "GET"),
                               headers=dict({"Content-Type": "application/json"}, **(cab or {})))
    try:
        with urllib.request.urlopen(r, timeout=120) as f:
            return f.status, f.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def caso(nome, fn, ok):
    try:
        r = fn()
        passou = bool(ok(r))
        det = "%s %s" % (r[0], r[1][:100]) if isinstance(r, tuple) else str(r)[:100]
    except Exception as ex:
        passou, det = False, "QUEBROU %s: %s" % (type(ex).__name__, ex)
    res.append(dict(caso=nome, passou=passou, detalhe=det))
    print(("OK  " if passou else "FALHA ") + nome + " -> " + det, flush=True)


def _grande():
    s = socket.create_connection(("127.0.0.1", 8841), timeout=10)
    s.sendall(b"POST /api/foto HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n" % (90 * 2 ** 20))
    d = s.recv(2000)
    s.close()
    return (int(d.split(b" ")[1]), d)



nao_vaza = lambda r: r[0] in (400, 404) and b"import" not in r[1] and b"SCAN3D" not in r[1][:20] or r[0] == 404
caso("arquivo fora da pasta (../)", lambda: req("/../scan3d/__init__.py"), lambda r: r[0] == 404)
caso("arquivo fora pela saída (%2e%2e)", lambda: req("/saida/%2e%2e/%2e%2e/scan3d/__init__.py"), lambda r: r[0] == 404)
caso("barra invertida", lambda: req("/saida/..\\..\\scan3d\\__init__.py"), lambda r: r[0] == 404)
caso("nome reservado CON", lambda: req("/CON"), lambda r: r[0] == 404)
caso("rota desconhecida", lambda: req("/api/apagar_tudo", {"x": 1}), lambda r: r[0] == 404)
caso("JSON quebrado", lambda: req("/api/modelar", b"{nao e json"), lambda r: r[0] in (400, 500) and b"erro" in r[1])
caso("lista no lugar de objeto", lambda: req("/api/modelar", [1, 2]), lambda r: r[0] == 400)
caso("corpo vazio", lambda: req("/api/modelar", b""), lambda r: r[0] == 413)
caso("corpo de 90 MB (recusa sem ler)", lambda: req("/api/foto", b"x", cab={"Content-Length": str(90 * 2 ** 20)}) if False else
     _grande(), lambda r: r[0] == 413)
caso("modelar sem formas", lambda: req("/api/modelar", {"passos": []}), lambda r: r[0] == 400)
caso("201 formas", lambda: req("/api/modelar", {"passos": [{"forma": "esfera", "raio": 2}] * 201}), lambda r: r[0] == 400)
caso("res absurda (teto)", lambda: req("/api/modelar", {"passos": [{"forma": "esfera", "raio": 10}], "res": 10 ** 9}), lambda r: r[0] == 200)
caso("desenho vazio", lambda: req("/api/modelar", {"passos": [{"forma": "inflar", "desenho": "data:image/png;base64,iVBORw0KGgo=", "largura": 9, "profundidade": 3}]}),
     lambda r: r[0] == 400)
caso("foto em base64 de lixo", lambda: req("/api/foto", {"imagem": "@@@@"}), lambda r: r[0] == 400)
caso("foto sem imagem", lambda: req("/api/foto", {}), lambda r: r[0] == 400)
caso("vídeo inexistente", lambda: req("/api/video", {"caminho": "Z:\\nao\\existe.mp4"}), lambda r: r[0] == 400)
caso("vídeo = arquivo do sistema (recusa)", lambda: req("/api/video", {"caminho": "C:\\Windows\\win.ini"}), lambda r: r[0] == 400)
caso("tarefa que não existe", lambda: req("/api/tarefa?id=../../x"), lambda r: r[0] == 404)


def junto():
    out = []
    ts = [threading.Thread(target=lambda: out.append(req("/api/ping")[0])) for _ in range(100)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    return out


caso("100 pedidos ao mesmo tempo", junto, lambda r: r.count(200) == 100)
caso("servidor vivo no fim", lambda: req("/api/ping"), lambda r: r[0] == 200)
p = sum(r["passou"] for r in res)
print("\nRESULTADO: %d de %d" % (p, len(res)))
if len(sys.argv) > 1:
    json.dump(dict(passou=p, total=len(res), casos=res), open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)

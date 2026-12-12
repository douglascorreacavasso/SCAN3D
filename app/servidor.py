# -*- coding: utf-8 -*-
"""SCAN3D — janela tipo Paint 3D (servidor local, só nesta máquina). Escrito pelo Claude em 17-18/11/2026.

Abre com INICIAR_SCAN3D.bat (pasta de cima). Porta 8841 (variável SCAN3D_PORTA muda).
Abas: Modelar (formas, juntar/cortar, oco, espelho) · Foto → 3D · Vídeo → 3D · Linhas e eixos. Tudo exporta STL/OBJ/DXF.
Cada uso vira episódio no grafo (E:\\NERAEL_GEP\\scan3d.gep.sqlite) quando o grafo está disponível.
"""
import base64
import json
import os
import shutil
import sys
import threading
import time
import traceback
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

AQUI = os.path.dirname(os.path.abspath(__file__))
PROGRAMA = os.path.dirname(AQUI)
sys.path.insert(0, PROGRAMA)
import cv2  # noqa: E402
import numpy as np  # noqa: E402

from scan3d import contorno as C, escanear as E, linhas as L, modelagem as M, reconstrucao as RC  # noqa: E402
from qualidade.calibracao import estado_historico
from qualidade.sessao import Reservas, SessaoOcupada, gravar_json, pedido_local
from qualidade.fila import Fila, FilaCheia
RESERVAS = Reservas()

WEB = os.path.join(AQUI, "web")
SAIDA = os.path.join(PROGRAMA, "SAIDA", "app")
VENDOR_ORIG = os.environ.get("SCAN3D_THREE_DIR", "")
PORTA = int(os.environ.get("SCAN3D_PORTA", "8841"))
CORPO_MAX = 80 * 2 ** 20
FILA = None
TRAVA_FILA = threading.Lock()
TRAVA_ADMISSAO = threading.Lock()

def fila():
    global FILA
    with TRAVA_FILA:
        if FILA is None:
            FILA = Fila(os.path.join(SAIDA, "_tarefas.sqlite3"))
        return FILA
TRAVA_PESADA = threading.Semaphore(1)          # uma conta pesada por vez (RAM)
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".json": "application/json", ".png": "image/png", ".jpg": "image/jpeg", ".stl": "model/stl", ".obj": "text/plain; charset=utf-8",
         ".dxf": "application/dxf", ".ply": "application/octet-stream", ".glb": "model/gltf-binary", ".ico": "image/x-icon"}


def caminho_seguro(base, rel):
    alvo = os.path.realpath(os.path.join(base, rel.lstrip("/\\")))
    if not alvo.startswith(os.path.realpath(base) + os.sep):
        return None
    nome = os.path.basename(alvo).split(".")[0].upper()
    if nome in {"CON", "PRN", "AUX", "NUL"} or (nome[:3] in ("COM", "LPT") and nome[3:].isdigit()):
        return None
    return alvo


def _pasta_nova(tipo):
    p = os.path.join(SAIDA, time.strftime("%Y%m%d_%H%M%S_") + tipo + "_" + uuid.uuid4().hex[:6])
    os.makedirs(p, exist_ok=True)
    return p


def _links(pasta, arqs):
    rel = os.path.relpath(pasta, SAIDA).replace("\\", "/")
    return {k: "/saida/%s/%s" % (rel, os.path.basename(v)) for k, v in arqs.items() if v and os.path.isfile(v)}


def _img_b64(d):
    s = str(d or "")
    if "," in s[:100]:
        s = s.split(",", 1)[1]
    try:
        dados = base64.b64decode(s, validate=False)
    except Exception:
        raise ValueError("imagem em base64 inválida")
    img, _ = C.ler_imagem(dados)
    return img


def _png_b64(img):
    return "data:image/png;base64," + base64.b64encode(cv2.imencode(".png", img)[1].tobytes()).decode()


def _grafo(tipo, texto, arquivo=None):
    try:
        from scan3d import aprendizado as A
        g = A._gep()
        try:
            n = g.no("app_" + tipo, "uso da janela: " + tipo, tipo="acao", camada="app")
            g.episodio(entrada=texto[:600], saida_arquivo=arquivo if arquivo and os.path.isfile(arquivo) else None, nos=[n])
        finally:
            g.fechar()
    except Exception:
        pass


# ===================================================================== ações
def modelar(d):
    passos = [dict(p) for p in (d.get("passos") or []) if isinstance(p, dict)]
    if len(passos) > 200:
        raise ValueError("formas demais (máx. 200)")
    for p in passos:
        if p.get("desenho"):                                  # desenho da tela (preto preenchido no branco) -> máscara
            g = cv2.cvtColor(_img_b64(p.pop("desenho")), cv2.COLOR_BGR2GRAY)
            mk = (g < 128).astype(np.uint8)
            if mk.sum() < 20:
                raise ValueError("o desenho está vazio: desenhe um contorno fechado")
            ys, xs = np.nonzero(mk)
            mk = mk[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            p["mascara"] = np.pad(mk, 2)
    res = int(max(32, min(200, int(d.get("res", 112)))))
    with TRAVA_PESADA:
        malha, _ = M.construir({"nome": d.get("nome") or "modelo", "passos": passos}, res=res, suavizar=int(d.get("suavizar", 2)))
    if not len(malha.f):
        raise ValueError("o resultado ficou vazio (os cortes comeram tudo?)")
    cores = [M_cor(p.get("cor")) for p in passos if p.get("forma") and p.get("op", "juntar") != "cortar"]
    malha.cores = np.tile(np.uint8(cores[0] if cores else (200, 200, 205)), (len(malha.v), 1))
    pasta = _pasta_nova("modelo")
    arqs = M.exportar_tudo(malha, pasta, M._nome_seguro(d.get("nome") or "modelo"), formatos=("stl", "obj", "dxf", "ply"))
    json.dump({"passos": [{k: v for k, v in p.items() if k != "mascara"} for p in passos], "res": res}, open(os.path.join(pasta, "receita.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    _grafo("modelar", "modelo %s com %d passos" % (d.get("nome"), len(passos)), arqs.get("stl"))
    return dict(modelo=malha.para_visor(), resumo=malha.resumo(), arquivos=_links(pasta, arqs))


def M_cor(c):
    from scan3d.ficha import cor_rgb
    return cor_rgb(c)


def foto(d):
    img = _img_b64(d.get("imagem"))
    caixa = d.get("caixa")
    ponto = d.get("ponto")
    seg = C.segmentar(img, caixa=caixa, ponto=ponto)
    fotos = [RC.Vista(seg["mascara"], img, float(d.get("yaw", 0)), float(d.get("pitch", 10)), nome="foto1")]
    for k, extra in enumerate(d.get("extras") or []):
        im2 = _img_b64(extra.get("imagem"))
        s2 = C.segmentar(im2, caixa=extra.get("caixa"), ponto=extra.get("ponto"))
        fotos.append(RC.Vista(s2["mascara"], im2, float(extra.get("yaw", 90)), float(extra.get("pitch", 10)),
                              yaw_aproximado=bool(extra.get("aproximado", True)), nome="foto%d" % (k + 2)))
    with TRAVA_PESADA:
        malha, rel = RC.reconstruir(fotos, altura_mm=float(d.get("altura_mm", 100)), res=int(max(48, min(160, int(d.get("res", 112))))),
                                    simetria=bool(d.get("simetria", True)), nome="foto3d")
    rot, nomes = RC.camadas_da_malha(malha)
    malha.rotulos = rot
    pasta = _pasta_nova("foto")
    arqs = M.exportar_tudo(malha, pasta, "foto3d", formatos=("stl", "obj", "dxf", "ply"), nomes_rotulos=nomes)
    cv2.imencode(".png", img)[1].tofile(os.path.join(pasta, "foto1.png"))
    prev = C.desenhar(img, seg)
    _grafo("foto", "foto → 3D (%d foto(s)), evidência %s" % (len(fotos), rel.get("evidencia")), arqs.get("stl"))
    return dict(modelo=malha.para_visor(), evidencia=RC.malha_evidencia(malha).para_visor(), relatorio=_limpo(rel),
                recorte=_png_b64(prev), confianca_recorte=seg["confianca"], arquivos=_links(pasta, arqs))


def linhas(d):
    img = _img_b64(d.get("imagem"))
    seg = L.segmentos(img)
    vps, cam = L.pontos_de_fuga(img, seg)
    mk = None
    try:
        mk = C.segmentar(img, caixa=d.get("caixa"), ponto=d.get("ponto"))["mascara"]
    except Exception:
        pass
    els = L.elipses(img, mk)
    eixo = L.eixo_de_simetria(mk) if mk is not None else None
    out = L.desenhar(img, seg, vps, els, eixo)
    return dict(imagem=_png_b64(out), segmentos=int(len(seg)), pontos_de_fuga=[{k: v for k, v in p.items() if k != "indices"} for p in vps],
                camera=cam, elipses=els[:20], eixo=eixo)


def video(d):
    cam = str(d.get("caminho") or "").strip().strip('"')
    if not cam or not (os.path.isfile(cam) or os.path.isdir(cam)):
        raise ValueError("caminho do vídeo ou da pasta de quadros não encontrado")
    if os.path.isfile(cam) and os.path.splitext(cam)[1].lower() not in (".mp4", ".avi", ".mkv", ".mov", ".webm", ".m4v", ".wmv"):
        raise ValueError("isso não é um vídeo (aceito .mp4, .avi, .mkv, .mov, .webm, .m4v, .wmv ou uma pasta de quadros)")
    tid = uuid.uuid4().hex[:10]
    pasta = _pasta_nova("video")
    def rodar(t, log):
        try:
            with TRAVA_PESADA:
                cx = d.get("caixa")
                malha, rel = E.escanear(cam, pasta, altura_mm=float(d.get("altura_mm", 100)), caixa=cx, n_chaves=int(d.get("chaves", 12)),
                                        volta_graus=float(d["volta_graus"]) if d.get("volta_graus") not in (None, "") else None,
                                        pitch=float(d.get("pitch", 10)), res=int(max(48, min(160, int(d.get("res", 112))))),
                                        passo=int(max(1, int(d.get("passo", 1)))), ao_progredir=log)
            arqs = {k: os.path.join(pasta, "escaneado." + k) for k in ("stl", "obj", "dxf", "ply")}
            arqs["quinas_dxf"] = os.path.join(pasta, "escaneado_quinas.dxf")
            arqs["contrato"] = os.path.join(pasta, "contrato_geometria.json")
            t.update(estado="pronto", modelo=malha.para_visor(), evidencia=RC.malha_evidencia(malha).para_visor(), relatorio=_limpo(rel),
                     arquivos=_links(pasta, arqs))
            _grafo("video", "vídeo → 3D: %s" % cam, arqs["stl"])
        except Exception as ex:
            t.update(estado="erro", erro="%s: %s" % (type(ex).__name__, ex))
    fila().enviar(tid, dict(pasta=pasta, tipo="video"), rodar)
    return dict(tarefa=tid)


# ===================================================================== ESCANEAR (06/12): fotos + vídeos -> objeto 3D
SESSOES = os.path.join(SAIDA, "escaneamentos")
EXT_VIDEO = (".mp4", ".avi", ".mkv", ".mov", ".webm", ".m4v", ".wmv")
EXT_FOTO = (".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff")


def _medidas(d):
    out = {}
    for k in ("altura_mm", "largura_mm", "profundidade_mm"):
        v = d.get(k)
        if v in (None, ""):
            continue
        v = float(v)
        if not (0.5 <= v <= 5000):
            raise ValueError("%s fora do normal (0,5 a 5000 mm)" % k)
        out[k] = v
    return out


def escanear_fg(d):
    """Pedido: {sessao?, fotos: [{imagem (base64), nome, caixa?}], caminhos: [arquivos de foto/vídeo ou pastas],
    videos: [{caminho, ini_s?, fim_s?, quadros?}], medidas: {altura_mm, largura_mm, profundidade_mm}, retificar: bool}.
    Tudo o que entra fica guardado na sessão: mandar mais fotos ou vídeos depois escaneia de novo com TUDO junto
    (cada vista a mais aperta a forma e aumenta a resolução)."""
    from scan3d import fotogrametria as FG
    sid = str(d.get("sessao") or "").strip() or (time.strftime("%Y%m%d_%H%M%S_") + uuid.uuid4().hex)
    RESERVAS.reservar(sid)
    try:
        return _escanear_sessao(d, sid, FG)
    except BaseException:
        RESERVAS.liberar(sid)
        raise


def _escanear_sessao(d, sid, FG):
    pasta = os.path.join(SESSOES, sid)
    ent = os.path.join(pasta, "entradas")
    os.makedirs(ent, exist_ok=True)
    arq_ses = os.path.join(pasta, "sessao.json")
    ses = json.load(open(arq_ses, encoding="utf-8")) if os.path.isfile(arq_ses) else dict(fotos=[], videos=[], rodadas=0)
    # fotos enviadas pela janela
    for f in (d.get("fotos") or [])[:80]:
        img = _img_b64(f.get("imagem"))
        nome = "foto_%03d.png" % (len(ses["fotos"]) + 1)
        cv2.imencode(".png", img)[1].tofile(os.path.join(ent, nome))
        cx = f.get("caixa")
        ses["fotos"].append(dict(arquivo=nome, nome=str(f.get("nome") or nome)[:80], caixa=[float(x) for x in cx][:4] if cx else None))
    # arquivos e pastas do PC (caminho colado)
    for c in (d.get("caminhos") or [])[:40]:
        c = str(c).strip().strip('"')
        if not c:
            continue
        if os.path.isdir(c):
            for a in sorted(os.listdir(c))[:200]:
                if os.path.splitext(a)[1].lower() in EXT_FOTO:
                    ses["fotos"].append(dict(caminho=os.path.join(c, a), nome=a[:80]))
                elif os.path.splitext(a)[1].lower() in EXT_VIDEO:
                    ses["videos"].append(dict(caminho=os.path.join(c, a)))
        elif os.path.isfile(c) and os.path.splitext(c)[1].lower() in EXT_FOTO:
            ses["fotos"].append(dict(caminho=c, nome=os.path.basename(c)[:80]))
        elif os.path.isfile(c) and os.path.splitext(c)[1].lower() in EXT_VIDEO:
            ses["videos"].append(dict(caminho=c))
        else:
            raise ValueError("não achei ou não sei ler: %s (aceito fotos, vídeos ou uma pasta)" % c[:160])
    for v in (d.get("videos") or [])[:10]:
        c = str(v.get("caminho") or "").strip().strip('"')
        if not os.path.isfile(c) or os.path.splitext(c)[1].lower() not in EXT_VIDEO:
            raise ValueError("vídeo não encontrado: %s" % c[:160])
        ses["videos"].append(dict(caminho=c, ini_s=v.get("ini_s"), fim_s=v.get("fim_s"), quadros=v.get("quadros")))
    if "medidas" in d:
        ses["medidas"] = _medidas(d.get("medidas") or {})
    ses["retificar"] = bool(d.get("retificar", ses.get("retificar", True)))
    if len(ses["fotos"]) > FG.FOTOS_MAX:
        raise ValueError("fotos demais (%d; máximo %d)" % (len(ses["fotos"]), FG.FOTOS_MAX))
    if not ses["fotos"] and not ses["videos"]:
        raise ValueError("mande pelo menos 3 fotos ou 1 vídeo do objeto")
    ses["rodadas"] = ses.get("rodadas", 0) + 1
    while os.path.exists(os.path.join(pasta, "rodada_%02d" % ses["rodadas"])):
        ses["rodadas"] += 1
    gravar_json(arq_ses, ses)
    tid = uuid.uuid4().hex[:10]
    def rodar(t, log):
        try:
            with TRAVA_PESADA:
                saida = os.path.join(pasta, "rodada_%02d" % ses["rodadas"])
                fotos = [dict(caminho=f.get("caminho") or os.path.join(ent, f["arquivo"]), nome=f["nome"], caixa=f.get("caixa")) for f in ses["fotos"]]
                ant = FG.RETIFICAR
                FG.RETIFICAR = dict(angulo_graus=12.0, area_min_frac=0.004, forca=1.0, prender=0.05) if ses["retificar"] else None
                metodo = "fotogrametria"
                try:
                    malha, rel, cena = FG.escanear(fotos, ses["videos"], ses.get("medidas"), saida, ao_progredir=log,
                                                       cache_dir=os.path.join(PROGRAMA, "DADOS", "cache_sift"))
                except ValueError as ex:
                    # objeto liso/brilhante: as fotos não casam. Com vídeo girando, cai no motor de rastreio antigo
                    if not ses["videos"]:
                        raise ValueError(str(ex) + ". Dica: objeto liso precisa de vídeo girando (aba Vídeo → 3D) ou de "
                                         "marcas (fita, adesivos, pó) para as fotos casarem.")
                    log("fotogrametria não fechou (%s); usando o vídeo girando" % ex)
                    metodo = "video_girando"
                    alt = (ses.get("medidas") or {}).get("altura_mm", 100.0)
                    malha, rel = E.escanear(ses["videos"][0]["caminho"], saida, altura_mm=alt, ao_progredir=log)
                finally:
                    FG.RETIFICAR = ant
            gravar_json(arq_ses, ses)
            nome = "escaneado"
            arqs = {k: os.path.join(saida, nome + "." + k) for k in ("stl", "obj", "ply")}
            arqs["pontos"] = os.path.join(saida, nome + "_pontos.ply")
            nuvem = []
            if metodo == "fotogrametria":
                P = FG.nuvem_em_mm(cena)
                if len(P) > 6000:
                    P = P[np.random.default_rng(0).choice(len(P), 6000, replace=False)]
                nuvem = np.round(P, 2).tolist()
            ev = RC.malha_evidencia(malha).para_visor() if getattr(malha, "evidencia", None) is not None else None
            t.update(estado="pronto", metodo=metodo, modelo=malha.para_visor(), evidencia=ev, nuvem=nuvem, relatorio=_limpo(rel),
                     arquivos=_links(saida, arqs), rodada=ses["rodadas"], n_fotos=len(ses["fotos"]), n_videos=len(ses["videos"]),
                     stl_caminho=arqs["stl"])
            _grafo("escanear", "escanear (%s): %d fotos, %d vídeos, medidas %s" % (metodo, len(ses["fotos"]), len(ses["videos"]),
                                                                                  ses.get("medidas")), arqs["stl"])
        except Exception as ex:
            t.update(estado="erro", erro="%s: %s" % (type(ex).__name__, ex))
    fila().enviar(tid, dict(pasta=pasta, sessao=sid, tipo="escanear"), rodar, finalizar=lambda: RESERVAS.liberar(sid))
    return dict(tarefa=tid, sessao=sid, fotos=len(ses["fotos"]), videos=len(ses["videos"]))


def _limpo(rel):
    return json.loads(json.dumps(rel, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))


def foto_ia(d):
    """Opção nova (20/11): foto -> 3D pelo MOTOR 3D aberto (offline, E:\\MOTOR_3D_ABERTO). Usa o MESMO recorte do SCAN3D
    (caixa/clique) e manda o objeto já sem fundo para o motor. O caminho antigo (/api/foto) continua igual."""
    motor_dir = os.environ.get("SCAN3D_MOTOR3D_DIR", "")
    if motor_dir:
        sys.path.insert(0, motor_dir)
    import cliente_motor3d as M3
    img = _img_b64(d.get("imagem"))
    seg = C.segmentar(img, caixa=d.get("caixa"), ponto=d.get("ponto"))
    mk = (seg["mascara"] > 0).astype(np.uint8)
    rgba = np.dstack([img, mk * 255]).astype(np.uint8)
    ys, xs = np.nonzero(mk)
    if len(xs) < 20:
        raise ValueError("não achei o objeto na foto: arraste uma caixa em volta dele")
    m = int(0.12 * max(np.ptp(xs), np.ptp(ys)))
    rgba = rgba[max(0, ys.min() - m):ys.max() + m, max(0, xs.min() - m):xs.max() + m]
    url = "data:image/png;base64," + base64.b64encode(cv2.imencode(".png", rgba)[1].tobytes()).decode()
    with TRAVA_PESADA:
        r = M3.gerar({"imagem": url, "altura_mm": float(d.get("altura_mm", 100)), "mimetismo": bool(d.get("mimetismo", True)),
                      "nome": "scan3d_ia"})
    _grafo("foto_ia", "foto -> 3D pelo motor aberto; imprimivel=%s" % (r.get("impressao") or {}).get("imprimivel"))
    return dict(modelo=r["visor"], arquivos=r["arquivos"], impressao=r.get("impressao"), regras=r.get("regras"),
                recorte=_png_b64(C.desenhar(img, seg)), confianca_recorte=seg["confianca"])


# ===================================================================== Modelar estilo Blender + Impressora (01/12)
PARA_IMPRESSORA = os.environ.get("SCAN3D_IMPRESSORA_DIR", os.path.join(os.path.dirname(PROGRAMA), "PARA_IMPRESSORA"))
OPS_BLENDER = {"novo", "importar", "posicoes", "transformar_peca", "extrudar", "inset", "bevel", "loop_cut", "subdividir", "cortar_plano",
               "espelhar", "spin", "ponte", "preencher", "mesclar", "apagar", "suavizar", "normais", "triangular", "duplicar", "separar",
               "juntar", "modificador", "impressao", "desfazer", "refazer", "peca", "todas"}


def blender(d):
    from scan3d import blender_vivo as BV
    op = str(d.get("op") or "")
    if op not in OPS_BLENDER:
        raise ValueError("operação do Modelar desconhecida: %s" % op)
    d = dict(d)
    d.pop("caminho", None)                                   # caminho de arquivo só pelas rotas próprias
    r = BV.pedir(d)
    if not r.get("ok"):
        raise ValueError(r.get("erro") or "o Blender recusou")
    return r


def blender_importar(d):
    """Arquivo escolhido na tela (STL/OBJ/PLY/GLB em base64) ou o último resultado do Foto/Vídeo -> 3D."""
    from scan3d import blender_vivo as BV
    nome = M._nome_seguro(d.get("nome") or "importado")[:40]
    ext = str(d.get("extensao") or "stl").lower().strip(".")
    if ext not in ("stl", "obj", "ply", "glb"):
        raise ValueError("formato não aceito (STL, OBJ, PLY ou GLB)")
    pasta = _pasta_nova("importado")
    cam = os.path.join(pasta, nome + "." + ext)
    if d.get("de_saida"):
        orig = caminho_seguro(SAIDA, str(d["de_saida"]).replace("/saida/", "", 1))
        if not orig or not os.path.isfile(orig):
            raise ValueError("arquivo do resultado não encontrado")
        shutil.copy2(orig, cam)
    else:
        dados = str(d.get("dados") or "")
        dados = dados.split(",", 1)[1] if "," in dados[:100] else dados
        b = base64.b64decode(dados)
        if not b or len(b) > 60 * 2 ** 20:
            raise ValueError("arquivo vazio ou maior que 60 MB")
        if ext == "stl":                                     # bateria 01/12: texto qualquer passava como STL binário
            binario = len(b) >= 84 and len(b) == 84 + 50 * int.from_bytes(b[80:84], "little")
            texto = b[:5].lower() == b"solid" and b"facet" in b[:4096] and b"vertex" in b[:4096]
            if not (binario or texto):
                raise ValueError("isso não é um STL válido (nem binário nem texto)")
        open(cam, "wb").write(b)
    r = BV.pedir({"op": "importar", "caminho": cam, "nome": nome, "camada": d.get("camada") or "Importados"})
    if not r.get("ok"):
        raise ValueError(r.get("erro") or "não consegui abrir o arquivo")
    return r


def _triangulos(pecas=None):
    from scan3d import blender_vivo as BV
    r = BV.pedir({"op": "triangulos", "pecas": pecas or [], "com_malha": False})
    if not r.get("ok"):
        raise ValueError(r.get("erro"))
    return r["pecas"]


def enviar_impressora(d):
    """Botão 'Enviar para a impressora': grava as peças em 3MF (padrão), STL ou OBJ na pasta PARA_IMPRESSORA."""
    from scan3d import blender_vivo as BV
    from scan3d import fatiador as FT
    fmt = str(d.get("formato") or "3mf").lower()
    pecas = d.get("pecas") or []
    os.makedirs(PARA_IMPRESSORA, exist_ok=True)
    base = time.strftime("%Y%m%d_%H%M%S_") + M._nome_seguro(d.get("nome") or "modelo")[:40]
    cam = os.path.join(PARA_IMPRESSORA, base + "." + fmt)
    if fmt == "3mf":
        FT.salvar_3mf(cam, _triangulos(pecas), base)
    elif fmt in ("stl", "obj", "ply", "glb"):
        r = BV.pedir({"op": "exportar", "caminho": cam, "formato": fmt, "pecas": pecas, "com_malha": False})
        if not r.get("ok"):
            raise ValueError(r.get("erro"))
    else:
        raise ValueError("formato: 3MF, STL, OBJ, PLY ou GLB")
    chk = BV.pedir({"op": "impressao", "com_malha": False})
    _grafo("enviar_impressora", "modelo enviado para a impressora em %s" % fmt, cam)
    return dict(arquivo=cam, pasta=PARA_IMPRESSORA, conferencia=chk)


def fatiar(d):
    from scan3d import fatiador as FT
    with TRAVA_PESADA:
        r = FT.fatiar(_triangulos(d.get("pecas") or []), d.get("ajustes") or {})
    os.makedirs(PARA_IMPRESSORA, exist_ok=True)
    base = time.strftime("%Y%m%d_%H%M%S_") + M._nome_seguro(d.get("nome") or "modelo")[:40]
    gc = os.path.join(PARA_IMPRESSORA, base + ".gcode")
    open(gc, "w", encoding="utf-8").write(r["gcode"])
    prev, cortada = FT.previa(r["camadas"])
    _grafo("fatiar", "fatiado: %s camadas, %s g" % (r["resumo"]["camadas"], r["resumo"]["gramas"]), gc)
    return dict(resumo=r["resumo"], ajustes=r["ajustes"], previa=prev, previa_cortada=cortada, gcode=gc, mesa=r["ajustes"]["mesa"])



ROTAS = {"/api/modelar": modelar, "/api/foto": foto, "/api/linhas": linhas, "/api/video": video, "/api/foto_ia": foto_ia,
         "/api/blender": blender, "/api/blender_importar": blender_importar, "/api/enviar_impressora": enviar_impressora,
         "/api/fatiar": fatiar, "/api/escanear": escanear_fg}


# ===================================================================== servidor
class H(BaseHTTPRequestHandler):
    server_version = "SCAN3D/1.0"

    def log_message(self, *a):
        pass

    def _resp(self, codigo, corpo, tipo="application/json; charset=utf-8"):
        if isinstance(corpo, (dict, list)):
            corpo = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(corpo)
        except (ConnectionError, OSError):
            pass

    def do_GET(self):
        if not pedido_local(self.headers, PORTA):
            return self._resp(403, {"erro": "acesso local não autorizado"})
        u = urlparse(self.path)
        caminho = unquote(u.path)
        if caminho == "/api/calibracao":
            return self._resp(200, estado_historico(PROGRAMA))
        if caminho == "/api/ping":
            return self._resp(200, {"ok": True, "programa": "SCAN3D"})
        if caminho == "/api/tarefas":
            return self._resp(200, fila().listar())
        if caminho == "/api/tarefa":
            tid = (u.query.split("id=")[-1] if "id=" in u.query else "")[:20]
            t = fila().consultar(tid)
            if not t:
                return self._resp(404, {"erro": "tarefa não existe"})
            return self._resp(200, {k: v for k, v in t.items() if k != "pasta"} | {"segundos": round(t.get("fim", time.time()) - t["inicio"])})
        if caminho.startswith("/saida/"):
            alvo = caminho_seguro(SAIDA, caminho[len("/saida/"):])
        elif caminho.startswith("/vendor/"):
            alvo = caminho_seguro(os.path.join(WEB, "vendor"), caminho[len("/vendor/"):])
        else:
            alvo = caminho_seguro(WEB, "index.html" if caminho in ("/", "") else caminho)
        if alvo and os.path.basename(alvo).startswith("_tarefas.sqlite3"):
            return self._resp(404, {"erro": "não encontrado"})
        if not alvo or not os.path.isfile(alvo):
            return self._resp(404, {"erro": "não encontrado"})
        ext = os.path.splitext(alvo)[1].lower()
        with open(alvo, "rb") as fh:
            dados = fh.read()
        self._resp(200, dados, TIPOS.get(ext, "application/octet-stream"))

    def do_POST(self):
        if not pedido_local(self.headers, PORTA, post=True):
            return self._resp(403, {"erro": "acesso local não autorizado"})
        rota = urlparse(self.path).path
        fn = ROTAS.get(rota)
        if fn is None:
            return self._resp(404, {"erro": "rota desconhecida"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._resp(400, {"erro": "tamanho inválido"})
        if n <= 0 or n > CORPO_MAX:
            return self._resp(413, {"erro": "pedido vazio ou grande demais (máx. 80 MB)"})
        try:
            d = json.loads(self.rfile.read(n).decode("utf-8"))
            if not isinstance(d, dict):
                raise ValueError("o pedido tem de ser um objeto JSON")
            if rota in ("/api/video", "/api/escanear"):
                with TRAVA_ADMISSAO:
                    if not fila().tem_vaga():
                        raise FilaCheia("Fila cheia. Nenhuma entrada adicionada.")
                    resultado = fn(d)
                return self._resp(200, resultado)
            return self._resp(200, fn(d))
        except (SessaoOcupada, FilaCheia) as ex:
            return self._resp(409, {"erro": str(ex)})
        except (ValueError, FileNotFoundError, KeyError, TypeError) as ex:
            return self._resp(400, {"erro": str(ex)[:300]})
        except Exception as ex:
            traceback.print_exc()
            return self._resp(500, {"erro": "%s: %s" % (type(ex).__name__, str(ex)[:300])})


def preparar():
    os.makedirs(SAIDA, exist_ok=True)
    dst = os.path.join(WEB, "vendor", "three")
    if not os.path.isfile(os.path.join(dst, "three.module.min.js")) and os.path.isdir(VENDOR_ORIG):
        shutil.copytree(VENDOR_ORIG, dst, dirs_exist_ok=True)


def main():
    preparar()
    srv = ThreadingHTTPServer(("127.0.0.1", PORTA), H)
    srv.daemon_threads = True
    fila()  # só depois de reservar a porta
    print("SCAN3D aberto em http://127.0.0.1:%d" % PORTA, flush=True)
    try:
        srv.serve_forever()
    finally:
        srv.server_close()
        if FILA is not None:
            FILA.fechar()


if __name__ == "__main__":
    main()

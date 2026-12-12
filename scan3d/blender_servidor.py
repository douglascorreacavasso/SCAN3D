# -*- coding: utf-8 -*-
# SCAN3D — SERVIDOR DE MODELAGEM QUE RODA DENTRO DO BLENDER 2.93 (bmesh/bpy de verdade, sem janela).
# Escrito pelo Claude em 01/12/2026 a pedido do doug ("modelar estilo Blender, com todas as ferramentas do Blender").
# Abre com: blender -b --factory-startup --python blender_servidor.py -- <porta>
# Fala JSON por linha em 127.0.0.1:<porta>. Cada pedido {"op": ..., ...} -> resposta {"ok": true, ...} ou {"ok": false, "erro": ...}.
# Coordenadas na conversa: as do SCAN3D/three.js (mm, Y para cima, Z para a frente). Dentro do Blender: Z para cima.
import base64
import json
import math
import socket
import sys
import traceback

import bmesh
import bpy
from mathutils import Matrix, Vector

PORTA = int(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else 8842
OBJETOS = {}          # nome -> bmesh
CAMADAS = {}          # nome -> camada (grupo de peças)
ATIVO = [None]
DESFAZER, REFAZER = [], []


# ----------------------------------------------------------------- conversão de eixos
def de3(v):           # three (x, y para cima, z frente) -> blender (x, -z, y)
    return Vector((float(v[0]), -float(v[2]), float(v[1])))


def para3(v):         # blender -> three
    return (v.x, v.z, -v.y)


def bm_ativo():
    if ATIVO[0] not in OBJETOS:
        raise ValueError("nenhuma peça ativa")
    return OBJETOS[ATIVO[0]]


def guardar_desfazer():
    DESFAZER.append({k: b.copy() for k, b in OBJETOS.items()} | {"__ativo__": ATIVO[0]})
    if len(DESFAZER) > 40:
        DESFAZER.pop(0)
    REFAZER.clear()


def tabelas(bm):
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.verts.index_update()
    bm.edges.index_update()
    bm.faces.index_update()


def malha(bm, nome):
    """Malha para o visor: vértices, triângulos (com a face de origem), arestas e a lista de faces."""
    tabelas(bm)
    vs = [c for v in bm.verts for c in para3(v.co)]
    tris, face_de_tri = [], []
    for f in bm.faces:
        idx = [v.index for v in f.verts]
        for k in range(1, len(idx) - 1):
            tris += [idx[0], idx[k], idx[k + 1]]
            face_de_tri.append(f.index)
    eds = [i for e in bm.edges for i in (e.verts[0].index, e.verts[1].index)]
    import array
    b = lambda tipo, xs: base64.b64encode(array.array(tipo, xs).tobytes()).decode()
    return dict(nome=nome, n_vertices=len(bm.verts), n_arestas=len(bm.edges), n_faces=len(bm.faces),
                posicoes=b("f", vs), indices=b("I", tris), face_de_tri=b("I", face_de_tri), arestas=b("I", eds),
                camada=CAMADAS.get(nome, "Peças"))


def cena():
    return dict(ativo=ATIVO[0], pecas=[dict(nome=n, camada=CAMADAS.get(n, "Peças"), vertices=len(b.verts), faces=len(b.faces))
                                       for n, b in OBJETOS.items()], desfazer=len(DESFAZER), refazer=len(REFAZER))


def sel(bm, d):
    tabelas(bm)
    vs = [bm.verts[i] for i in d.get("verts") or [] if 0 <= i < len(bm.verts)]
    es = [bm.edges[i] for i in d.get("arestas") or [] if 0 <= i < len(bm.edges)]
    fs = [bm.faces[i] for i in d.get("faces") or [] if 0 <= i < len(bm.faces)]
    return vs, es, fs


def normal_media(fs, vs):
    n = Vector()
    for f in fs:
        n += f.normal
    if n.length < 1e-9:
        for v in vs:
            n += v.normal
    return n.normalized() if n.length > 1e-9 else Vector((0, 0, 1))


# ----------------------------------------------------------------- objetos (bpy) para modificadores
def para_objeto(nome, bm):
    me = bpy.data.meshes.new(nome)
    bm.to_mesh(me)
    ob = bpy.data.objects.new(nome, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def de_objeto(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)
    return bm


def limpar_cena():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for c in list(bpy.data.curves):
        bpy.data.curves.remove(c)
    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)


# ----------------------------------------------------------------- operações
def op_novo(d):
    forma = d.get("forma", "cubo")
    t = float(d.get("tamanho", 40))
    bm = bmesh.new()
    if forma == "cubo":
        bmesh.ops.create_cube(bm, size=t)
    elif forma == "esfera_uv":
        bmesh.ops.create_uvsphere(bm, u_segments=int(d.get("segmentos", 32)), v_segments=int(d.get("aneis", 16)), diameter=t / 2)
    elif forma == "icoesfera":
        bmesh.ops.create_icosphere(bm, subdivisions=int(d.get("subdivisoes", 2)), diameter=t / 2)
    elif forma == "cilindro":
        bmesh.ops.create_cone(bm, cap_ends=True, segments=int(d.get("segmentos", 32)), diameter1=t / 2, diameter2=t / 2, depth=float(d.get("altura", t)))
    elif forma == "cone":
        bmesh.ops.create_cone(bm, cap_ends=True, segments=int(d.get("segmentos", 32)), diameter1=t / 2, diameter2=0, depth=float(d.get("altura", t)))
    elif forma == "plano":
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=t / 2)
    elif forma == "grade":
        bmesh.ops.create_grid(bm, x_segments=int(d.get("divisoes", 10)), y_segments=int(d.get("divisoes", 10)), size=t / 2)
    elif forma == "circulo":
        bmesh.ops.create_circle(bm, cap_ends=True, segments=int(d.get("segmentos", 32)), radius=t / 2)
    elif forma == "toro":
        R, r = t / 2, float(d.get("raio_tubo", t / 8))
        mseg, nseg = int(d.get("segmentos", 32)), int(d.get("aneis", 12))
        vs = []
        for i in range(mseg):
            a = 2 * math.pi * i / mseg
            for j in range(nseg):
                b = 2 * math.pi * j / nseg
                vs.append(bm.verts.new(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b))))
        for i in range(mseg):
            for j in range(nseg):
                a, b2 = i * nseg + j, ((i + 1) % mseg) * nseg + j
                c, e = ((i + 1) % mseg) * nseg + (j + 1) % nseg, i * nseg + (j + 1) % nseg
                bm.faces.new((vs[a], vs[b2], vs[c], vs[e]))
    elif forma == "macaco":
        bmesh.ops.create_monkey(bm)
        bmesh.ops.scale(bm, vec=Vector((t / 2, t / 2, t / 2)), verts=bm.verts)
    else:
        raise ValueError("forma desconhecida: " + forma)
    if d.get("posicao"):
        bmesh.ops.translate(bm, vec=de3(d["posicao"]), verts=bm.verts)
    nome = d.get("nome") or forma
    base, k = nome, 2
    while nome in OBJETOS:
        nome, k = "%s.%d" % (base, k), k + 1
    guardar_desfazer()
    OBJETOS[nome] = bm
    CAMADAS[nome] = d.get("camada") or "Peças"
    ATIVO[0] = nome
    return {}


def op_importar(d):
    limpar_cena()
    cam = d["caminho"]
    ext = cam.lower().rsplit(".", 1)[-1]
    if ext == "stl":
        bpy.ops.import_mesh.stl(filepath=cam)
    elif ext == "obj":
        bpy.ops.import_scene.obj(filepath=cam)
    elif ext == "ply":
        bpy.ops.import_mesh.ply(filepath=cam)
    elif ext in ("glb", "gltf"):
        bpy.ops.import_scene.gltf(filepath=cam)
    else:
        raise ValueError("formato não aceito: " + ext)
    guardar_desfazer()
    nomes = []
    for ob in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.transform(ob.matrix_world)
        if not bm.faces or len(bm.faces) > FACES_MAX:
            bm.free()
            continue
        nome = base = d.get("nome") or ob.name
        k = 2
        while nome in OBJETOS:                         # não apagar uma peça que já existe com o mesmo nome
            nome, k = "%s_%d" % (base, k), k + 1
        OBJETOS[nome] = bm
        CAMADAS[nome] = d.get("camada") or "Importados"
        nomes.append(nome)
    limpar_cena()
    if not nomes:
        raise ValueError("o arquivo não tem malha")
    ATIVO[0] = nomes[0]
    return dict(importados=nomes)


def op_posicoes(d):
    """O visor moveu vértices (mover/girar/escalar com ou sem edição proporcional): grava as posições novas."""
    bm = bm_ativo()
    tabelas(bm)
    guardar_desfazer() if d.get("guardar", True) else None
    for i, p in zip(d["verts"], d["posicoes"]):
        if 0 <= i < len(bm.verts):
            bm.verts[i].co = de3(p)
    bm.normal_update()
    return {}


def op_transformar_peca(d):
    bm = bm_ativo()
    guardar_desfazer()
    M = Matrix.Identity(4)
    if d.get("mover"):
        M = Matrix.Translation(de3(d["mover"])) @ M
    if d.get("girar"):
        g = d["girar"]
        M = (Matrix.Rotation(math.radians(g[0]), 4, "X") @ Matrix.Rotation(math.radians(-g[2]), 4, "Y") @ Matrix.Rotation(math.radians(g[1]), 4, "Z")) @ M
    if d.get("escala"):
        e = d["escala"]
        M = Matrix.Diagonal((float(e[0]), float(e[2]), float(e[1]), 1.0)) @ M
    bm.transform(M)
    return {}


def op_extrudar(d):
    bm = bm_ativo()
    vs, es, fs = sel(bm, d)
    guardar_desfazer()
    dist = float(d.get("distancia", 5))
    if d.get("individual") and fs:
        r = bmesh.ops.extrude_discrete_faces(bm, faces=fs)
        for f in r["faces"]:
            bmesh.ops.translate(bm, vec=f.normal * dist, verts=f.verts)
        return dict(selecao=dict(faces=[f.index for f in r["faces"]]))
    geom = fs or es or vs
    if not geom:
        raise ValueError("selecione algo para extrudar")
    n = normal_media(fs, vs) if not d.get("direcao") else de3(d["direcao"]).normalized()
    r = bmesh.ops.extrude_face_region(bm, geom=list(fs) + list(es) + list(vs)) if fs else (
        bmesh.ops.extrude_edge_only(bm, edges=es) if es else bmesh.ops.extrude_vert_indiv(bm, verts=vs))
    novos = [g for g in r.get("geom", r.get("verts", [])) if isinstance(g, bmesh.types.BMVert)] if "geom" in r else r["verts"]
    bmesh.ops.translate(bm, vec=n * dist, verts=novos)
    if fs:
        bmesh.ops.delete(bm, geom=fs, context="FACES") if d.get("tirar_original") else None
    bm.normal_update()
    tabelas(bm)
    novas_faces = [g.index for g in r.get("geom", []) if isinstance(g, bmesh.types.BMFace)]
    return dict(selecao=dict(faces=novas_faces, verts=[v.index for v in novos]))


def op_inset(d):
    bm = bm_ativo()
    _, _, fs = sel(bm, d)
    if not fs:
        raise ValueError("selecione faces para o inset")
    guardar_desfazer()
    if d.get("individual"):
        bmesh.ops.inset_individual(bm, faces=fs, thickness=float(d.get("espessura", 2)), depth=float(d.get("profundidade", 0)))
    else:
        bmesh.ops.inset_region(bm, faces=fs, thickness=float(d.get("espessura", 2)), depth=float(d.get("profundidade", 0)))
    return {}


def op_bevel(d):
    bm = bm_ativo()
    vs, es, fs = sel(bm, d)
    geom = es or vs or [e for f in fs for e in f.edges]
    if not geom:
        raise ValueError("selecione arestas (ou vértices) para o chanfro")
    guardar_desfazer()
    bmesh.ops.bevel(bm, geom=list(set(geom)), offset=float(d.get("largura", 2)), offset_type="OFFSET", segments=int(d.get("segmentos", 3)),
                    profile=float(d.get("perfil", 0.5)), affect="VERTICES" if (vs and not es) else "EDGES", clamp_overlap=True)
    return {}


def anel_de_arestas(e0):
    """Arestas do anel que passa pela aresta (o que o Loop Cut do Blender corta)."""
    anel, fila = {e0}, [e0]
    while fila:
        e = fila.pop()
        for l in e.link_loops:
            if len(l.face.verts) != 4:
                continue
            oposta = l.link_loop_next.link_loop_next.edge
            if oposta not in anel:
                anel.add(oposta)
                fila.append(oposta)
    return list(anel)


def op_loop_cut(d):
    bm = bm_ativo()
    _, es, _ = sel(bm, d)
    if not es:
        raise ValueError("clique numa aresta para o corte em laço")
    guardar_desfazer()
    anel = anel_de_arestas(es[0])
    bmesh.ops.subdivide_edges(bm, edges=anel, cuts=int(d.get("cortes", 1)), use_grid_fill=True, smooth=float(d.get("suave", 0)))
    return dict(arestas_do_anel=len(anel))


def op_subdividir(d):
    bm = bm_ativo()
    vs, es, fs = sel(bm, d)
    es = es or list({e for f in fs for e in f.edges}) or list(bm.edges)
    guardar_desfazer()
    bmesh.ops.subdivide_edges(bm, edges=es, cuts=int(d.get("cortes", 1)), use_grid_fill=True, smooth=float(d.get("suave", 0)))
    return {}


def op_cortar_plano(d):
    """Faca reta / bissecção: corta a peça por um plano; pode jogar fora um lado ou separar em duas peças."""
    bm = bm_ativo()
    guardar_desfazer()
    co, no = de3(d.get("ponto", (0, 0, 0))), de3(d.get("normal", (0, 1, 0))).normalized()
    modo = d.get("modo", "so_cortar")
    if modo == "separar":
        b2 = bm.copy()
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no, clear_outer=True)
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary])
        geom2 = list(b2.verts) + list(b2.edges) + list(b2.faces)
        bmesh.ops.bisect_plane(b2, geom=geom2, plane_co=co, plane_no=no, clear_inner=True)
        bmesh.ops.holes_fill(b2, edges=[e for e in b2.edges if e.is_boundary])
        nome2 = ATIVO[0] + "_parte2"
        OBJETOS[nome2] = b2
        CAMADAS[nome2] = CAMADAS.get(ATIVO[0], "Peças")
        return dict(nova=nome2)
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no, clear_outer=(modo == "tirar_frente"), clear_inner=(modo == "tirar_tras"))
    if modo != "so_cortar" and d.get("tampar", True):
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary])
    return {}


def op_espelhar(d):
    bm = bm_ativo()
    guardar_desfazer()
    eixo = {"x": "X", "y": "Z", "z": "Y"}[d.get("eixo", "x")]
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.mirror(bm, geom=geom, axis=eixo, merge_dist=float(d.get("juntar", 0.01)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return {}


def op_spin(d):
    bm = bm_ativo()
    vs, es, fs = sel(bm, d)
    geom = list(fs) + list(es) + list(vs) or (list(bm.verts) + list(bm.edges) + list(bm.faces))
    guardar_desfazer()
    bmesh.ops.spin(bm, geom=geom, cent=de3(d.get("centro", (0, 0, 0))), axis=de3(d.get("eixo", (0, 1, 0))).normalized(),
                   angle=math.radians(float(d.get("angulo", 360))), steps=int(d.get("passos", 12)), use_duplicate=bool(d.get("duplicar", False)))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.01)
    return {}


def op_ponte(d):
    bm = bm_ativo()
    _, es, fs = sel(bm, d)
    es = es or [e for f in fs for e in f.edges]
    guardar_desfazer()
    if fs:
        bmesh.ops.delete(bm, geom=fs, context="FACES_ONLY")
        bm.edges.ensure_lookup_table()
        es = [e for e in es if e.is_valid]
    bmesh.ops.bridge_loops(bm, edges=es)
    return {}


def op_preencher(d):
    bm = bm_ativo()
    vs, es, _ = sel(bm, d)
    guardar_desfazer()
    bmesh.ops.contextual_create(bm, geom=list(vs) + list(es))
    return {}


def op_mesclar(d):
    bm = bm_ativo()
    vs, es, fs = sel(bm, d)
    vs = list(set(vs) | {v for e in es for v in e.verts} | {v for f in fs for v in f.verts})
    if not vs:
        raise ValueError("selecione vértices para mesclar")
    guardar_desfazer()
    if d.get("modo") == "distancia":
        bmesh.ops.remove_doubles(bm, verts=vs, dist=float(d.get("distancia", 0.1)))
    else:
        c = sum((v.co for v in vs), Vector()) / len(vs)
        bmesh.ops.pointmerge(bm, verts=vs, merge_co=c)
    return {}


def op_apagar(d):
    bm = bm_ativo()
    vs, es, fs = sel(bm, d)
    guardar_desfazer()
    modo = d.get("modo", "apagar")
    if modo == "dissolver":
        if fs:
            bmesh.ops.dissolve_faces(bm, faces=fs)
        elif es:
            bmesh.ops.dissolve_edges(bm, edges=es)
        elif vs:
            bmesh.ops.dissolve_verts(bm, verts=vs)
    else:
        if fs:
            bmesh.ops.delete(bm, geom=fs, context="FACES")
        elif es:
            bmesh.ops.delete(bm, geom=es, context="EDGES")
        elif vs:
            bmesh.ops.delete(bm, geom=vs, context="VERTS")
    return {}


def op_suavizar(d):
    bm = bm_ativo()
    vs, es, fs = sel(bm, d)
    vs = list(set(vs) | {v for e in es for v in e.verts} | {v for f in fs for v in f.verts}) or list(bm.verts)
    guardar_desfazer()
    for _ in range(int(d.get("voltas", 3))):
        bmesh.ops.smooth_vert(bm, verts=vs, factor=float(d.get("fator", 0.5)), use_axis_x=True, use_axis_y=True, use_axis_z=True)
    return {}


def op_normais(d):
    bm = bm_ativo()
    guardar_desfazer()
    if d.get("inverter"):
        _, _, fs = sel(bm, d)
        bmesh.ops.reverse_faces(bm, faces=fs or list(bm.faces))
    else:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return {}


def op_triangular(d):
    bm = bm_ativo()
    guardar_desfazer()
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return {}


def op_duplicar(d):
    bm = bm_ativo()
    vs, es, fs = sel(bm, d)
    guardar_desfazer()
    geom = list(fs) + list(es) + list(vs) or (list(bm.verts) + list(bm.edges) + list(bm.faces))
    r = bmesh.ops.duplicate(bm, geom=geom)
    novos = [g for g in r["geom"] if isinstance(g, bmesh.types.BMVert)]
    if d.get("mover"):
        bmesh.ops.translate(bm, vec=de3(d["mover"]), verts=novos)
    return {}


def op_separar(d):
    """Separar: a seleção (faces) vira outra peça; ou cada pedaço solto vira uma peça (modo 'soltos')."""
    bm = bm_ativo()
    guardar_desfazer()
    if d.get("modo") == "soltos":
        tabelas(bm)
        vistos, pedacos = set(), []
        for f0 in bm.faces:
            if f0.index in vistos:
                continue
            grupo, fila = set(), [f0]
            while fila:
                f = fila.pop()
                if f.index in grupo:
                    continue
                grupo.add(f.index)
                for e in f.edges:
                    for f2 in e.link_faces:
                        if f2.index not in grupo:
                            fila.append(f2)
            vistos |= grupo
            pedacos.append(grupo)
        if len(pedacos) <= 1:
            return dict(pecas=1)
        base = ATIVO[0]
        for k, grupo in enumerate(pedacos):
            b2 = bm.copy()
            tabelas(b2)
            bmesh.ops.delete(b2, geom=[f for f in b2.faces if f.index not in grupo], context="FACES")
            OBJETOS["%s_%d" % (base, k + 1)] = b2
            CAMADAS["%s_%d" % (base, k + 1)] = CAMADAS.get(base, "Peças")
        del OBJETOS[base]
        ATIVO[0] = "%s_1" % base
        return dict(pecas=len(pedacos))
    _, _, fs = sel(bm, d)
    if not fs:
        raise ValueError("selecione as faces que viram outra peça")
    idx = {f.index for f in fs}
    b2 = bm.copy()
    tabelas(b2)
    bmesh.ops.delete(b2, geom=[f for f in b2.faces if f.index not in idx], context="FACES")
    bmesh.ops.delete(bm, geom=fs, context="FACES")
    nome = d.get("nome") or ATIVO[0] + "_separada"
    OBJETOS[nome] = b2
    CAMADAS[nome] = CAMADAS.get(ATIVO[0], "Peças")
    return dict(nova=nome)


def op_juntar(d):
    nomes = [n for n in d.get("pecas") or [] if n in OBJETOS and n != ATIVO[0]]
    bm = bm_ativo()
    guardar_desfazer()
    me = bpy.data.meshes.new("tmp")
    for n in nomes:
        OBJETOS[n].to_mesh(me)
        bm.from_mesh(me)
        del OBJETOS[n]
    bpy.data.meshes.remove(me)
    return {}


MODIFICADORES = {
    "subdivisao": "SUBSURF", "espessura": "SOLIDIFY", "matriz": "ARRAY", "espelho": "MIRROR", "chanfro": "BEVEL", "booleano": "BOOLEAN",
    "remesh": "REMESH", "reduzir": "DECIMATE", "deformar": "SIMPLE_DEFORM", "seguir_tracado": "CURVE", "parafuso": "SCREW",
    "suavizar": "SMOOTH", "suavizar_corretivo": "CORRECTIVE_SMOOTH", "esferizar": "CAST", "onda": "WAVE", "triangular": "TRIANGULATE",
    "soldar": "WELD", "deslocar": "DISPLACE", "casca_wire": "WIREFRAME", "aparar_borda": "EDGE_SPLIT",
}


def op_modificador(d):
    """Aplica um modificador do Blender na peça ativa (e já 'aplica', como Ctrl+A no Blender)."""
    tipo = d["tipo"]
    if tipo not in MODIFICADORES:
        raise ValueError("modificador desconhecido: " + tipo)
    p = d.get("params") or {}
    bm = bm_ativo()
    guardar_desfazer()
    limpar_cena()
    ob = para_objeto(ATIVO[0], bm)
    m = ob.modifiers.new("m", MODIFICADORES[tipo])
    if tipo == "subdivisao":
        m.levels = m.render_levels = int(p.get("niveis", 2))
    elif tipo == "espessura":
        m.thickness, m.offset = float(p.get("espessura", 2)), float(p.get("lado", -1))
        m.use_even_offset = True
    elif tipo == "matriz":
        m.count = int(p.get("copias", 3))
        m.use_relative_offset, m.use_constant_offset = False, True
        m.constant_offset_displace = de3(p.get("deslocamento", (30, 0, 0)))
        m.use_merge_vertices = bool(p.get("unir", False))
    elif tipo == "espelho":
        eixo = p.get("eixo", "x")
        m.use_axis = (eixo == "x", eixo == "z", eixo == "y")
        m.use_clip, m.use_mirror_merge = True, True
    elif tipo == "chanfro":
        m.width, m.segments = float(p.get("largura", 2)), int(p.get("segmentos", 3))
        m.limit_method = "ANGLE"
    elif tipo == "booleano":
        outro = p.get("com")
        if outro not in OBJETOS:
            raise ValueError("escolha a outra peça para o booleano")
        ob2 = para_objeto(outro, OBJETOS[outro])
        ob2.hide_set(True)
        m.object = ob2
        m.operation = {"juntar": "UNION", "cortar": "DIFFERENCE", "intersecao": "INTERSECT"}[p.get("operacao", "cortar")]
        m.solver = "EXACT"
    elif tipo == "remesh":
        m.mode, m.voxel_size = "VOXEL", float(p.get("voxel_mm", 1.0))
    elif tipo == "reduzir":
        m.ratio = float(p.get("fracao", 0.5))
    elif tipo == "deformar":
        m.deform_method = {"dobrar": "BEND", "torcer": "TWIST", "afunilar": "TAPER", "esticar": "STRETCH"}[p.get("modo", "dobrar")]
        m.angle = math.radians(float(p.get("angulo", 45)))
        m.factor = float(p.get("fator", 0.5))
        m.deform_axis = {"x": "X", "y": "Z", "z": "Y"}[p.get("eixo", "y")]
    elif tipo == "seguir_tracado":
        pts = p.get("pontos") or []
        if len(pts) < 2:
            raise ValueError("desenhe o traçado com 2 pontos ou mais")
        cu = bpy.data.curves.new("tracado", "CURVE")
        cu.dimensions = "3D"
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for k, q in enumerate(pts):
            v = de3(q)
            sp.points[k].co = (v.x, v.y, v.z, 1)
        if p.get("suave", True):
            sp.type = "NURBS"
            sp.use_endpoint_u = True
            sp.order_u = min(4, len(pts))
        obc = bpy.data.objects.new("tracado", cu)
        bpy.context.scene.collection.objects.link(obc)
        m.object = obc
        m.deform_axis = {"x": "POS_X", "y": "POS_Z", "z": "NEG_Y", "-x": "NEG_X"}[p.get("eixo", "x")]
    elif tipo == "parafuso":
        m.angle = math.radians(float(p.get("angulo", 360)))
        m.screw_offset = float(p.get("passo", 0))
        m.steps = m.render_steps = int(p.get("passos", 32))
        m.axis = {"x": "X", "y": "Z", "z": "Y"}[p.get("eixo", "y")]
    elif tipo in ("suavizar", "suavizar_corretivo"):
        m.iterations = int(p.get("voltas", 5))
        if tipo == "suavizar":
            m.factor = float(p.get("fator", 0.5))
    elif tipo == "esferizar":
        m.factor = float(p.get("fator", 0.5))
    elif tipo == "onda":
        m.height, m.width = float(p.get("altura", 2)), float(p.get("largura", 10))
    elif tipo == "soldar":
        m.merge_threshold = float(p.get("distancia", 0.1))
    elif tipo == "deslocar":
        m.strength = float(p.get("forca", 2))
    elif tipo == "casca_wire":
        m.thickness = float(p.get("espessura", 1))
    novo = de_objeto(ob)
    OBJETOS[ATIVO[0]] = novo
    limpar_cena()
    return {}


def op_impressao(d):
    bm = bm_ativo()
    soltas = sum(1 for e in bm.edges if not e.is_manifold)
    bordas = sum(1 for e in bm.edges if e.is_boundary)
    return dict(arestas_nao_manifold=soltas, buracos=bordas, volume_mm3=round(bm.calc_volume(signed=False), 1),
                imprime=(soltas == 0 and bordas == 0 and len(bm.faces) > 0))


def op_exportar(d):
    """Exporta as peças (todas ou as pedidas) para STL/OBJ/PLY no caminho dado (mm, Y para cima)."""
    nomes = d.get("pecas") or list(OBJETOS)
    limpar_cena()
    for n in nomes:
        bm = OBJETOS[n].copy()
        bmesh.ops.triangulate(bm, faces=bm.faces)
        para_objeto(n, bm)
    bpy.ops.object.select_all(action="SELECT")
    cam, fmt = d["caminho"], d.get("formato", "stl")
    if fmt == "stl":
        bpy.ops.export_mesh.stl(filepath=cam, use_selection=True, axis_forward="-Z", axis_up="Y", batch_mode="OFF")
    elif fmt == "obj":
        bpy.ops.export_scene.obj(filepath=cam, use_selection=True, axis_forward="-Z", axis_up="Y", use_materials=False)
    elif fmt == "ply":
        bpy.ops.export_mesh.ply(filepath=cam, use_selection=True, axis_forward="-Z", axis_up="Y")
    elif fmt == "glb":
        bpy.ops.export_scene.gltf(filepath=cam, export_format="GLB", use_selection=True)
    else:
        raise ValueError("formato: " + fmt)
    limpar_cena()
    return dict(arquivo=cam)


def op_triangulos(d):
    """Triângulos de todas as peças (coordenadas do SCAN3D), para o fatiador e o 3MF."""
    out = []
    for n in d.get("pecas") or list(OBJETOS):
        bm = OBJETOS[n].copy()
        bmesh.ops.triangulate(bm, faces=bm.faces)
        tabelas(bm)
        import array
        vs = array.array("f", [c for v in bm.verts for c in para3(v.co)])
        fs = array.array("I", [v.index for f in bm.faces for v in f.verts])
        out.append(dict(nome=n, posicoes=base64.b64encode(vs.tobytes()).decode(), indices=base64.b64encode(fs.tobytes()).decode()))
        bm.free()
    return dict(pecas=out)


def op_desfazer(d):
    if not DESFAZER:
        raise ValueError("nada para desfazer")
    REFAZER.append({k: b.copy() for k, b in OBJETOS.items()} | {"__ativo__": ATIVO[0]})
    est = DESFAZER.pop()
    ATIVO[0] = est.pop("__ativo__")
    OBJETOS.clear()
    OBJETOS.update(est)
    return {}


def op_refazer(d):
    if not REFAZER:
        raise ValueError("nada para refazer")
    DESFAZER.append({k: b.copy() for k, b in OBJETOS.items()} | {"__ativo__": ATIVO[0]})
    est = REFAZER.pop()
    ATIVO[0] = est.pop("__ativo__")
    OBJETOS.clear()
    OBJETOS.update(est)
    return {}


def op_peca(d):
    acao = d.get("acao")
    nome = d.get("nome")
    if acao == "ativar":
        if nome not in OBJETOS:
            raise ValueError("peça não existe")
        ATIVO[0] = nome
    elif acao == "renomear":
        novo = d["novo"]
        if novo in OBJETOS:
            raise ValueError("já existe uma peça com esse nome")
        OBJETOS[novo] = OBJETOS.pop(nome)
        CAMADAS[novo] = CAMADAS.pop(nome, "Peças")
        if ATIVO[0] == nome:
            ATIVO[0] = novo
    elif acao == "camada":
        CAMADAS[nome] = d.get("camada") or "Peças"
    elif acao == "apagar":
        guardar_desfazer()
        OBJETOS.pop(nome, None)
        if ATIVO[0] == nome:
            ATIVO[0] = next(iter(OBJETOS), None)
    elif acao == "limpar_tudo":
        guardar_desfazer()
        OBJETOS.clear()
        ATIVO[0] = None
    return {}


def op_todas(d):
    """Malha de todas as peças (o visor desenha as outras em cinza)."""
    return dict(todas=[malha(b, n) for n, b in OBJETOS.items()], com_malha=False)


OPS = {k[3:]: v for k, v in globals().items() if k.startswith("op_")}

# Limites (bateria de ataques 01/12): número fora do possível trava o Blender (subdividir 500 cortes, matriz 100000 cópias...).
LIMITES = {"tamanho": (0.01, 5000), "altura": (-5000, 5000), "distancia": (-5000, 5000), "cortes": (1, 64), "segmentos": (1, 256),
           "aneis": (2, 256), "niveis": (0, 5), "copias": (1, 200), "quantidade": (1, 200), "passos": (1, 512), "voltas": (0, 200),
           "voxel_mm": (0.1, 100), "fracao": (0.001, 1), "largura": (-5000, 5000), "espessura": (-1000, 1000), "angulo": (-3600, 3600),
           "fator": (-100, 100), "forca": (-5000, 5000), "passo": (-5000, 5000), "suave": (0, 1)}
FACES_MAX = 1_500_000


def conferir_limites(d):
    pecas = d.get("pecas")
    if pecas is not None:
        if not isinstance(pecas, list) or any(not isinstance(n, str) or n not in OBJETOS for n in pecas):
            raise ValueError("peça não existe: %s" % ", ".join(str(n) for n in (pecas if isinstance(pecas, list) else [pecas]) if n not in OBJETOS))
    if d.get("op") == "peca" and d.get("acao") in ("ativar", "renomear", "camada", "apagar") and d.get("nome") not in OBJETOS:
        raise ValueError("peça não existe: %s" % d.get("nome"))
    if d.get("op") == "peca" and d.get("acao") == "renomear":
        novo = str(d.get("novo") or "").strip()
        if not novo or len(novo) > 60:
            raise ValueError("nome novo vazio ou comprido demais (até 60 letras)")
        d["novo"] = novo
    for fonte in (d, d.get("params") or {}):
        if not isinstance(fonte, dict):
            raise ValueError("parâmetros inválidos")
        for k, (lo, hi) in LIMITES.items():
            if k in fonte:
                try:
                    v = float(fonte[k])
                except (TypeError, ValueError):
                    raise ValueError("%s precisa ser um número" % k)
                if not (lo <= v <= hi) or v != v:
                    raise ValueError("%s fora do possível (%g a %g)" % (k, lo, hi))
    # estimativa ANTES de rodar: o Blender não deixa interromper uma operação no meio
    bm = OBJETOS.get(ATIVO[0])
    if bm is None:
        return
    nf, ne, p, op = max(1, len(bm.faces)), max(1, len(bm.edges)), d.get("params") or {}, d.get("op")
    est = 0
    if op == "modificador":
        t = d.get("tipo")
        if t == "subdivisao":
            est = nf * 4 ** int(p.get("niveis", 2))
        elif t == "matriz":
            est = nf * int(p.get("copias", 3))
        elif t == "parafuso":
            est = ne * int(p.get("passos", 32))
        elif t == "chanfro":
            est = nf + ne * int(p.get("segmentos", 3))
        elif t == "remesh":
            xs = [v.co for v in bm.verts]
            if xs:
                dx, dy, dz = (max(c[i] for c in xs) - min(c[i] for c in xs) for i in range(3))
                est = 2 * (dx * dy + dy * dz + dx * dz) / float(p.get("voxel_mm", 1.0)) ** 2
    elif op in ("subdividir", "loop_cut"):
        est = nf * (int(d.get("cortes", 1)) + 1) ** 2
    elif op == "spin":
        est = ne * int(d.get("passos", 12))
    elif op == "bevel":
        est = nf + ne * int(d.get("segmentos", 3))
    if est > FACES_MAX:
        raise ValueError("isso daria umas %d faces (limite %d); use menos cortes/níveis/cópias ou um voxel maior" % (est, FACES_MAX))


def atender(d):
    op = d.get("op")
    if op == "ping":
        return dict(ok=True, versao=bpy.app.version_string)
    if op == "sair":
        raise SystemExit
    fn = OPS.get(op)
    if fn is None:
        return dict(ok=False, erro="operação desconhecida: %s" % op)
    try:
        conferir_limites(d)
        n_desf = len(DESFAZER)
        r = fn(d) or {}
        grandes = [n for n, b in OBJETOS.items() if len(b.faces) > FACES_MAX]
        if grandes:                                   # passou do tamanho que o visor e o fatiador aguentam: volta atrás
            if len(DESFAZER) > n_desf:
                op_desfazer({})
                REFAZER.pop()
            raise ValueError("a peça %s passaria de %d faces; use menos cortes/níveis/cópias" % (grandes[0], FACES_MAX))
        sem = r.pop("com_malha", None) is False
        r["ok"] = True
        r["cena"] = cena()
        if ATIVO[0] in OBJETOS and d.get("com_malha", True) and not sem:
            r["malha"] = malha(OBJETOS[ATIVO[0]], ATIVO[0])
        return r
    except SystemExit:
        raise
    except Exception as ex:
        return dict(ok=False, erro="%s: %s" % (type(ex).__name__, ex), rastro=traceback.format_exc()[-800:])


def principal():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", PORTA))
    s.listen(4)
    print("SCAN3D-BLENDER pronto na porta", PORTA, flush=True)
    while True:
        c, _ = s.accept()
        with c:
            f = c.makefile("rwb")
            for linha in f:
                try:
                    d = json.loads(linha.decode("utf-8"))
                except ValueError:
                    f.write((json.dumps(dict(ok=False, erro="JSON inválido")) + "\n").encode())
                    f.flush()
                    continue
                try:
                    r = atender(d)
                except SystemExit:
                    f.write(b'{"ok": true}\n')
                    f.flush()
                    return
                f.write((json.dumps(r) + "\n").encode("utf-8"))
                f.flush()


principal()

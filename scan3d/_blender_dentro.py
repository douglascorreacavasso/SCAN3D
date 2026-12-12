# -*- coding: utf-8 -*-
# SCAN3D — roda DENTRO do Blender 2.93 (blender -b --python _blender_dentro.py -- pedido.json). Escrito pelo Claude em 17/11/2026.
# Usa o próprio motor do Blender (código aberto) para: refazer a malha (remesh), suavizar, reduzir triângulos, dar espessura,
# conferir se imprime (arestas soltas, buracos), exportar (STL, OBJ, GLB, FBX, PLY, DXF) e desenhar de vários ângulos (Cycles).
import json
import math
import os
import sys
import traceback

import addon_utils
import bmesh
import bpy

pedido = json.load(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8"))
saida = {"ok": False, "passos": []}


def log(s):
    saida["passos"].append(s)


try:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ent = pedido["entrada"]
    ext = os.path.splitext(ent)[1].lower()
    if ext == ".stl":
        bpy.ops.import_mesh.stl(filepath=ent, axis_forward="-Z", axis_up="Y")      # SCAN3D: Y para cima -> Blender: Z para cima
    elif ext == ".ply":
        bpy.ops.import_mesh.ply(filepath=ent)
        for o in bpy.context.selected_objects:
            o.rotation_euler = (math.radians(90), 0, 0)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    elif ext == ".obj":
        bpy.ops.import_scene.obj(filepath=ent, axis_forward="-Z", axis_up="Y")
    elif ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=ent)
    else:
        raise ValueError("formato não aceito: " + ext)
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not objs:
        raise ValueError("arquivo sem malha")
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1 and pedido.get("juntar", True):
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    log("importado: %d vértices" % len(ob.data.vertices))
    tinha_cor = bool(ob.data.vertex_colors)
    fonte = None
    if tinha_cor and pedido.get("operacoes"):
        fonte = ob.copy()
        fonte.data = ob.data.copy()
        bpy.context.scene.collection.objects.link(fonte)
        fonte.hide_render = True
    for op in pedido.get("operacoes", []):
        t = op["tipo"]
        if t == "remesh":
            m = ob.modifiers.new("remesh", "REMESH")
            m.mode = "VOXEL"
            m.voxel_size = float(op.get("voxel_mm", 1.0)) / 1000.0 if pedido.get("em_metros") else float(op.get("voxel_mm", 1.0))
            m.use_smooth_shade = True
        elif t == "suavizar":
            m = ob.modifiers.new("suave", "CORRECTIVE_SMOOTH")
            m.iterations = int(op.get("voltas", 10))
            m.smooth_type = "LENGTH_WEIGHTED"
            m.use_only_smooth = True
        elif t == "reduzir":
            m = ob.modifiers.new("reduzir", "DECIMATE")
            m.ratio = float(op.get("fracao", 0.5))
        elif t == "espessura":
            m = ob.modifiers.new("espessura", "SOLIDIFY")
            m.thickness = float(op.get("mm", 2.0))
            m.offset = -1.0
        else:
            raise ValueError("operação desconhecida: " + t)
        bpy.ops.object.modifier_apply(modifier=m.name)
        log("%s: %d vértices" % (t, len(ob.data.vertices)))
    if fonte is not None:
        # o remesh apaga a cor: devolve a cor pela transferência de dados do original (ponto mais perto)
        if not ob.data.vertex_colors:
            ob.data.vertex_colors.new(name="Col")
        m = ob.modifiers.new("cor", "DATA_TRANSFER")
        m.object = fonte
        m.use_loop_data = True
        m.data_types_loops = {"VCOL"}
        m.loop_mapping = "POLYINTERP_NEAREST"
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.data.objects.remove(fonte, do_unlink=True)
        log("cor devolvida depois do remesh")
    # conferência de impressão (o mesmo que a caixa 3D Print do Blender olha)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    soltas = sum(1 for e in bm.edges if not e.is_manifold)
    bordas = sum(1 for e in bm.edges if e.is_boundary)
    vol = bm.calc_volume(signed=False)
    dims = list(ob.dimensions)
    bm.free()
    saida["impressao"] = dict(arestas_nao_manifold=soltas, arestas_de_buraco=bordas, volume=vol, tamanho=dims,
                              imprime=(soltas == 0 and bordas == 0))
    os.makedirs(pedido["pasta"], exist_ok=True)
    base = os.path.join(pedido["pasta"], pedido.get("nome", "blender"))
    arqs = {}
    for f in pedido.get("exportar", ["stl", "glb"]):
        p = base + "." + f
        if f == "stl":
            bpy.ops.export_mesh.stl(filepath=p, use_selection=False, axis_forward="-Z", axis_up="Y")
        elif f == "obj":
            bpy.ops.export_scene.obj(filepath=p, use_materials=False)
        elif f == "glb":
            bpy.ops.export_scene.gltf(filepath=p, export_format="GLB")
        elif f == "fbx":
            bpy.ops.export_scene.fbx(filepath=p)
        elif f == "ply":
            bpy.ops.export_mesh.ply(filepath=p, axis_forward="-Z", axis_up="Y")
        elif f == "dxf":
            addon_utils.enable("io_export_dxf", default_set=True)
            bpy.ops.export.dxf(filepath=p)
        arqs[f] = p
    saida["arquivos"] = arqs
    # desenho (Cycles: placa de vídeo se houver, senão processador)
    angs = pedido.get("render_yaws") or []
    if angs:
        cena = bpy.context.scene
        cena.render.engine = "CYCLES"
        cena.cycles.samples = int(pedido.get("amostras", 24))
        cena.cycles.use_denoising = True
        try:
            cena.cycles.denoiser = "OPENIMAGEDENOISE"
        except Exception:
            pass
        dispositivo = "CPU"
        try:
            prefs = bpy.context.preferences.addons["cycles"].preferences
            prefs.compute_device_type = "CUDA"
            prefs.get_devices()
            if any(d.type == "CUDA" for d in prefs.devices) and os.environ.get("SCAN3D_GPU", "1") != "0":
                for d in prefs.devices:
                    d.use = True
                cena.cycles.device = "GPU"
                dispositivo = "GPU (CUDA)"
        except Exception:
            pass
        saida["render_dispositivo"] = dispositivo
        cena.render.resolution_x = cena.render.resolution_y = int(pedido.get("lado", 640))
        mat = bpy.data.materials.new("cor")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Roughness"].default_value = 0.5
        if ob.data.vertex_colors:
            at = mat.node_tree.nodes.new("ShaderNodeAttribute")
            at.attribute_name = ob.data.vertex_colors[0].name
            mat.node_tree.links.new(at.outputs["Color"], bsdf.inputs["Base Color"])
        else:
            bsdf.inputs["Base Color"].default_value = (0.8, 0.8, 0.82, 1)
        ob.data.materials.clear()
        ob.data.materials.append(mat)
        mundo = bpy.data.worlds.new("mundo")
        cena.world = mundo
        mundo.use_nodes = True
        mundo.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
        luz = bpy.data.objects.new("sol", bpy.data.lights.new("sol", "SUN"))
        luz.data.energy = 3.0
        luz.rotation_euler = (math.radians(50), math.radians(10), math.radians(30))
        cena.collection.objects.link(luz)
        cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
        cena.collection.objects.link(cam)
        cena.camera = cam
        cam.data.type = "ORTHO"
        cen = [sum(c) / 8 for c in zip(*[ob.matrix_world @ __import__("mathutils").Vector(v) for v in ob.bound_box])]
        tam = max(ob.dimensions)
        cam.data.ortho_scale = tam * 1.35
        renders = []
        for y in angs:
            a = math.radians(float(y))
            pitch = math.radians(float(pedido.get("pitch", 15)))
            d = tam * 3
            # objeto com Y para cima (padrão do SCAN3D); no Blender o "para cima" é Z: STL/PLY do SCAN3D vêm com Y para cima
            # no Blender Z é para cima e a frente do robô (Z do SCAN3D) virou -Y
            cam.location = (cen[0] + d * math.sin(a) * math.cos(pitch), cen[1] - d * math.cos(a) * math.cos(pitch), cen[2] + d * math.sin(pitch))
            dirv = __import__("mathutils").Vector(cen) - cam.location
            cam.rotation_euler = dirv.to_track_quat("-Z", "Y").to_euler()
            p = "%s_render_yaw%d.png" % (base, int(y))
            cena.render.filepath = p
            bpy.ops.render.render(write_still=True)
            renders.append(p)
        saida["renders"] = renders
    saida["ok"] = True
except Exception as ex:
    saida["erro"] = "%s: %s" % (type(ex).__name__, ex)
    saida["rastro"] = traceback.format_exc()[-1500:]
json.dump(saida, open(pedido["resposta"], "w", encoding="utf-8"), ensure_ascii=False, indent=1)

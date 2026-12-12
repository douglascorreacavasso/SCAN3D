# -*- coding: utf-8 -*-
"""PROFESSOR DO SCANNER (roda DENTRO do Blender 2.93, sem janela). Claude, 06/12/2026, infraestrutura de teste.

Pega um ARQUIVO CERTO (um ou mais STL já montados, como as peças do BMO do Printables) e fotografa com câmera de
verdade de vários ângulos. Grava: fotos, cameras.json (K, R e t do OpenCV, mundo em mm com Z para cima) e verdade.stl.
O aluno (motor de rastreio / fotogrametria do SCAN3D) escaneia essas fotos e o laço compara com a verdade.

Uso: blender -b --factory-startup --python gabarito_professor_blender.py -- <pedido.json>
pedido = {pasta, stls: [caminhos], cores: {nome_do_arquivo: [r,g,b]}, cor_padrao, textura: bool, altura_mm,
          cima: "y"|"z", n_vistas, elevacoes: [graus], distancia_rel, lado_px, lente_mm, amostras, yaw_inicial}
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

ped = json.load(open(sys.argv[sys.argv.index("--") + 1:][0], encoding="utf-8"))
PASTA = ped["pasta"]
os.makedirs(os.path.join(PASTA, "fotos"), exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
cena = bpy.context.scene
cena.unit_settings.system = "NONE"

# ---------------------------------------------------------------- peças do arquivo certo
objs = []
for caminho in ped["stls"]:
    antes = set(bpy.data.objects)
    bpy.ops.import_mesh.stl(filepath=caminho)
    novos = [o for o in bpy.data.objects if o not in antes]
    for o in novos:
        o["arquivo"] = os.path.splitext(os.path.basename(caminho))[0]
        objs.append(o)
# unidade: arquivo em metro (peças < 1) vira mm; e o eixo de cima do arquivo vira o Z do Blender
bb = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
maior = max(max(v[k] for v in bb) - min(v[k] for v in bb) for k in range(3))
fator = 1000.0 if maior < 2.0 else 1.0
rot = Matrix.Rotation(math.radians(90), 4, "X") if ped.get("cima", "z") == "y" else Matrix.Identity(4)
for o in objs:
    o.matrix_world = rot @ Matrix.Scale(fator, 4) @ o.matrix_world
bpy.context.view_layer.update()
bb = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
mn = Vector([min(v[k] for v in bb) for k in range(3)])
mx = Vector([max(v[k] for v in bb) for k in range(3)])
esc = float(ped["altura_mm"]) / (mx.z - mn.z) if ped.get("altura_mm") else 1.0
desl = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
for o in objs:
    o.matrix_world = Matrix.Scale(esc, 4) @ Matrix.Translation(-desl) @ o.matrix_world
bpy.context.view_layer.update()
# a malha passa a ter as coordenadas finais em mm (senão a textura, que usa as coordenadas do objeto, sai lisa)
bpy.ops.object.select_all(action="DESELECT")
for o in objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def material(nome, cor, textura):
    mat = bpy.data.materials.new(nome)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.5
    if not textura:
        bsdf.inputs["Base Color"].default_value = tuple(cor) + (1,)
        return mat
    coord = nt.nodes.new("ShaderNodeTexCoord")
    ruido = nt.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 0.35
    ruido.inputs["Detail"].default_value = 8
    voro = nt.nodes.new("ShaderNodeTexVoronoi")
    voro.inputs["Scale"].default_value = 0.25
    rampa = nt.nodes.new("ShaderNodeValToRGB")
    rampa.color_ramp.elements[0].color = (cor[0] * 0.15, cor[1] * 0.15, cor[2] * 0.15, 1)
    rampa.color_ramp.elements[1].color = tuple(min(1.0, c * 1.2 + 0.1) for c in cor) + (1,)
    mistura = nt.nodes.new("ShaderNodeMixRGB")
    mistura.blend_type = "MULTIPLY"
    mistura.inputs["Fac"].default_value = 0.85
    nt.links.new(coord.outputs["Object"], ruido.inputs["Vector"])
    nt.links.new(coord.outputs["Object"], voro.inputs["Vector"])
    nt.links.new(ruido.outputs["Fac"], rampa.inputs["Fac"])
    nt.links.new(rampa.outputs["Color"], mistura.inputs["Color1"])
    nt.links.new(voro.outputs["Color"], mistura.inputs["Color2"])
    nt.links.new(mistura.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


cores = ped.get("cores", {})
for o in objs:
    cor = cores.get(o["arquivo"], ped.get("cor_padrao", [0.45, 0.75, 0.68]))
    o.data.materials.append(material("m_" + o.name, cor, bool(ped.get("textura"))))

# ---------------------------------------------------------------- fundo, luz, câmera
mundo = bpy.data.worlds.new("fundo")
cena.world = mundo
mundo.use_nodes = True
mundo.node_tree.nodes["Background"].inputs["Color"].default_value = (0.92, 0.92, 0.90, 1)
mundo.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
altura = float(ped.get("altura_mm") or (mx.z - mn.z))
for pos, energia in (((2, -2.5, 3), 3e6), ((-2.5, -1, 2), 1.5e6), ((0, 3, 2.5), 1e6)):
    bpy.ops.object.light_add(type="POINT", location=tuple(c * altura for c in pos))
    bpy.context.object.data.energy = energia * (altura / 100.0) ** 2
    bpy.context.object.data.shadow_soft_size = 0.6 * altura

cam_dados = bpy.data.cameras.new("cam")
cam_dados.lens, cam_dados.sensor_width, cam_dados.sensor_fit = float(ped.get("lente_mm", 35)), 36, "HORIZONTAL"
cam_dados.clip_start, cam_dados.clip_end = 1, 100000
cam = bpy.data.objects.new("cam", cam_dados)
cena.collection.objects.link(cam)
cena.camera = cam
W = int(ped.get("lado_px", 960))
H = int(W * 3 / 4)
cena.render.resolution_x, cena.render.resolution_y, cena.render.resolution_percentage = W, H, 100
cena.render.engine = "CYCLES"
cena.cycles.samples = int(ped.get("amostras", 16))
cena.cycles.use_denoising = True
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "CUDA"
    if any(d.type == "CUDA" for d in prefs.devices):
        cena.cycles.device = "GPU"
except Exception:
    pass
fx = cam_dados.lens / cam_dados.sensor_width * W
K = [[fx, 0, W / 2.0], [0, fx, H / 2.0], [0, 0, 1]]
alvo = Vector((0, 0, altura / 2))
DIST = float(ped.get("distancia_rel", 2.2)) * altura
N = int(ped.get("n_vistas", 24))
elevs = ped.get("elevacoes", [12, 32])
yaw0 = float(ped.get("yaw_inicial", 0))
vistas = []
for i in range(N):
    yaw = yaw0 + 360.0 * i / N
    elev = float(elevs[i % len(elevs)])
    a, e = math.radians(yaw), math.radians(elev)
    cam.location = alvo + Vector((DIST * math.sin(a) * math.cos(e), -DIST * math.cos(a) * math.cos(e), DIST * math.sin(e)))
    cam.rotation_euler = (alvo - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    nome = "vista_%03d.png" % i
    cena.render.filepath = os.path.join(PASTA, "fotos", nome)
    bpy.ops.render.render(write_still=True)
    w2c = cam.matrix_world.inverted()
    flip = Matrix(((1, 0, 0), (0, -1, 0), (0, 0, -1)))
    R = flip @ w2c.to_3x3()
    t = flip @ w2c.to_translation()
    vistas.append(dict(arquivo=nome, yaw=yaw, elevacao=elev, R=[list(r) for r in R], t=list(t), centro=list(cam.location)))

# verdade: todas as peças juntas num STL em mm, Z para cima
bpy.ops.object.select_all(action="DESELECT")
for o in objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.export_mesh.stl(filepath=os.path.join(PASTA, "verdade.stl"), use_selection=True)
bb = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
mn = [min(v[k] for v in bb) for k in range(3)]
mx = [max(v[k] for v in bb) for k in range(3)]
json.dump(dict(K=K, largura_px=W, altura_px=H, vistas=vistas, textura=bool(ped.get("textura")), caixa_mm=[mx[k] - mn[k] for k in range(3)],
               altura_mm=mx[2] - mn[2], eixo_cima="z", unidades="mm", professor=[os.path.basename(s) for s in ped["stls"]],
               pedido=ped), open(os.path.join(PASTA, "cameras.json"), "w", encoding="utf-8"), indent=1)
print("PROFESSOR PRONTO", PASTA, N, "vistas")

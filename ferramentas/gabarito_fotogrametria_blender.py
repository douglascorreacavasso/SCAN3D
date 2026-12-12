# -*- coding: utf-8 -*-
"""GABARITO DA FOTOGRAMETRIA (roda DENTRO do Blender 2.93, sem janela). Claude, 02/12/2026, infraestrutura de teste.

Monta um robozinho de teste com textura pintada (ou lisa), fotografa de N ângulos com câmera de verdade (perspectiva)
e grava: fotos, cameras.json (K, R e t no padrão do OpenCV, mundo em mm com Z para cima) e verdade.stl.
Serve para medir o scanner contra a resposta certa: ângulo achado x ângulo real, forma escaneada x forma real.

Uso: blender -b --factory-startup --python gabarito_fotogrametria_blender.py -- <pasta> <n_vistas> <textura|lisa> [lado_px] [distancia_mm]
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

arg = sys.argv[sys.argv.index("--") + 1:]
PASTA = arg[0]
N = int(arg[1]) if len(arg) > 1 else 16
TEXTURA = (arg[2] if len(arg) > 2 else "textura") == "textura"
LADO = int(arg[3]) if len(arg) > 3 else 960
DIST = float(arg[4]) if len(arg) > 4 else 230.0
os.makedirs(os.path.join(PASTA, "fotos"), exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
cena = bpy.context.scene
cena.unit_settings.system = "NONE"


def caixa(nome, tam, pos, chanfro=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    o = bpy.context.object
    o.name = nome
    o.scale = tam
    bpy.ops.object.transform_apply(scale=True)
    if chanfro:
        m = o.modifiers.new("b", "BEVEL")
        m.width, m.segments = chanfro, 3
    return o


def cilindro(nome, r, h, pos, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=pos, rotation=rot, vertices=32)
    o = bpy.context.object
    o.name = nome
    return o


# robozinho de ~100 mm: pernas com vão no meio (concavidade), corpo, cabeça, olhos, antena, braço só de um lado
pecas = [cilindro("perna_e", 7, 26, (-12, 0, 13)), cilindro("perna_d", 7, 26, (12, 0, 13)),
         caixa("corpo", (46, 34, 38), (0, 0, 45), 4), caixa("cabeca", (40, 32, 26), (0, 0, 78), 6),
         cilindro("olho_e", 4.5, 4, (-9, -16.5, 80), (math.radians(90), 0, 0)), cilindro("olho_d", 4.5, 4, (9, -16.5, 80), (math.radians(90), 0, 0)),
         cilindro("antena", 1.6, 12, (0, 0, 97)), caixa("braco", (8, 10, 26), (28, 0, 46), 2)]
bpy.ops.mesh.primitive_uv_sphere_add(radius=4, location=(0, 0, 104))
pecas.append(bpy.context.object)
for o in pecas:
    o.select_set(True)
bpy.context.view_layer.objects.active = pecas[2]
bpy.ops.object.convert(target="MESH")
bpy.ops.object.join()
robo = bpy.context.object
robo.name = "robo"

mat = bpy.data.materials.new("pintura")
mat.use_nodes = True
nt = mat.node_tree
bsdf = nt.nodes["Principled BSDF"]
bsdf.inputs["Roughness"].default_value = 0.55
if TEXTURA:
    coord = nt.nodes.new("ShaderNodeTexCoord")
    ruido = nt.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 0.35
    ruido.inputs["Detail"].default_value = 8
    voro = nt.nodes.new("ShaderNodeTexVoronoi")
    voro.inputs["Scale"].default_value = 0.25
    rampa = nt.nodes.new("ShaderNodeValToRGB")
    rampa.color_ramp.elements[0].color = (0.02, 0.05, 0.15, 1)
    rampa.color_ramp.elements[1].color = (0.95, 0.80, 0.45, 1)
    mistura = nt.nodes.new("ShaderNodeMixRGB")
    mistura.blend_type = "MULTIPLY"
    mistura.inputs["Fac"].default_value = 0.85
    nt.links.new(coord.outputs["Object"], ruido.inputs["Vector"])
    nt.links.new(coord.outputs["Object"], voro.inputs["Vector"])
    nt.links.new(ruido.outputs["Fac"], rampa.inputs["Fac"])
    nt.links.new(rampa.outputs["Color"], mistura.inputs["Color1"])
    nt.links.new(voro.outputs["Color"], mistura.inputs["Color2"])
    nt.links.new(mistura.outputs["Color"], bsdf.inputs["Base Color"])
else:
    bsdf.inputs["Base Color"].default_value = (0.85, 0.86, 0.88, 1)
robo.data.materials.append(mat)

# chão liso e fundo claro (como uma mesa giratória num fundo de papel)
mundo = bpy.data.worlds.new("fundo")
cena.world = mundo
mundo.use_nodes = True
mundo.node_tree.nodes["Background"].inputs["Color"].default_value = (0.92, 0.92, 0.90, 1)
mundo.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
for pos, energia in (((200, -250, 300), 3e6), ((-250, -100, 200), 1.5e6), ((0, 300, 250), 1e6)):
    bpy.ops.object.light_add(type="POINT", location=pos)
    bpy.context.object.data.energy = energia
    bpy.context.object.data.shadow_soft_size = 60

cam_dados = bpy.data.cameras.new("cam")
cam_dados.lens, cam_dados.sensor_width, cam_dados.sensor_fit = 35, 36, "HORIZONTAL"
cam_dados.clip_start, cam_dados.clip_end = 1, 10000
cam = bpy.data.objects.new("cam", cam_dados)
cena.collection.objects.link(cam)
cena.camera = cam
W, H = LADO, int(LADO * 3 / 4)
cena.render.resolution_x, cena.render.resolution_y, cena.render.resolution_percentage = W, H, 100
cena.render.engine = "CYCLES"
cena.cycles.samples = 16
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
alvo = Vector((0, 0, 55))
vistas = []
for i in range(N):
    yaw = 360.0 * i / N
    elev = 12.0 if i % 2 == 0 else 32.0
    dist = DIST
    a, e = math.radians(yaw), math.radians(elev)
    cam.location = alvo + Vector((dist * math.sin(a) * math.cos(e), -dist * math.cos(a) * math.cos(e), dist * math.sin(e)))
    cam.rotation_euler = (alvo - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    nome = "vista_%02d.png" % i
    cena.render.filepath = os.path.join(PASTA, "fotos", nome)
    bpy.ops.render.render(write_still=True)
    w2c = cam.matrix_world.inverted()
    R_bl = w2c.to_3x3()
    flip = Matrix(((1, 0, 0), (0, -1, 0), (0, 0, -1)))
    R = flip @ R_bl
    t = flip @ w2c.to_translation()
    vistas.append(dict(arquivo=nome, yaw=yaw, elevacao=elev, R=[list(r) for r in R], t=list(t), centro=list(cam.location)))

bpy.ops.object.select_all(action="DESELECT")
robo.select_set(True)
bpy.context.view_layer.objects.active = robo
bpy.ops.object.modifier_apply(modifier=robo.modifiers[0].name) if robo.modifiers else None
bpy.ops.export_mesh.stl(filepath=os.path.join(PASTA, "verdade.stl"), use_selection=True)
bb = [robo.matrix_world @ Vector(c) for c in robo.bound_box]
mn = [min(v[k] for v in bb) for k in range(3)]
mx = [max(v[k] for v in bb) for k in range(3)]
json.dump(dict(K=K, largura_px=W, altura_px=H, vistas=vistas, textura=TEXTURA, caixa_mm=[mx[k] - mn[k] for k in range(3)],
               altura_mm=mx[2] - mn[2], eixo_cima="z", unidades="mm"),
          open(os.path.join(PASTA, "cameras.json"), "w", encoding="utf-8"), indent=1)
print("GABARITO PRONTO", PASTA, N, "vistas")

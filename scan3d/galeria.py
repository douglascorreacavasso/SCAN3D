# -*- coding: utf-8 -*-
"""SCAN3D — publica réplicas 3D na GALERIA DE AVAL DO CIS (E:\\CIS_TESTE_DESAFIOS\\saidas\\_aval\\index.html).

Escrito pelo Claude em 17/11/2026 (infraestrutura). Cada réplica vira uma pasta saidas\\_robos3d\\<id>\\ com:
  entrada.png (a foto/quadro original, à esquerda na tela de aval), index.html (visor 3D que gira, à direita),
  modelo.visor.json (cor), evidencia.visor.json (verde observado, laranja inferido, vermelho desconhecido),
  arquivos para baixar (STL, OBJ, DXF) e item.json. O aval do doug (aprovado/reprovado/etiquetas/caixas) é gravado pelo
  próprio CIS em aprendizado\\aval_doug.jsonl e o SCAN3D lê com aprendizado.aprender_do_aval().
"""
import html
import json
import os
import shutil

import cv2
import numpy as np

CIS_TESTE = r"E:\CIS_TESTE_DESAFIOS"
BASE = os.path.join(CIS_TESTE, "saidas", "_robos3d")
VENDOR = r"E:\PROJETOS NERAEL\_NUCLEO_ROBOS\web\vendor\three"
GRUPO = "SCAN3D (réplicas 3D: girar e conferir)"

VISOR = r"""<!doctype html>
<html lang="pt-br"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SCAN3D — __TITULO__</title>
<style>
:root{--f:#f4f2ee;--p:#ffffff;--t:#2f3036;--fr:#6c6d76;--l:#dcd8d0;--ac:#6f8fb8}
html,body{margin:0;height:100%;background:var(--f);color:var(--t);font:15px/1.45 'Segoe UI',system-ui,sans-serif}
#v{position:absolute;inset:0}
#painel{position:absolute;left:10px;top:10px;max-width:330px;background:var(--p);border:1px solid var(--l);border-radius:10px;padding:10px 12px;box-shadow:0 2px 10px #0001}
#painel h1{font-size:16px;margin:0 0 6px}
#painel p{margin:4px 0;color:var(--fr);font-size:13.5px}
.bt{display:inline-block;margin:3px 3px 0 0;padding:5px 9px;border:1px solid var(--l);border-radius:8px;background:#faf9f6;color:var(--t);cursor:pointer;font:inherit;font-size:13.5px}
.bt.on{background:#e3ebf5;border-color:var(--ac)}
#leg{font-size:13px;margin-top:6px}#leg i{display:inline-block;width:11px;height:11px;border-radius:3px;margin:0 4px 0 8px;vertical-align:-1px}
a{color:var(--ac)}
@media (max-width:760px){#painel{max-width:62vw;padding:6px 8px}#painel p{display:none}#painel p:last-child{display:block}#painel h1{font-size:14px}}
</style></head><body><div id="v"></div>
<div id="painel"><h1>__TITULO__</h1>__RESUMO__
<div><button class="bt on" data-m="cor">Cor</button><button class="bt" data-m="ev">Evidência</button><button class="bt" data-m="fio">Malha</button></div>
<div><button class="bt" data-y="0">Frente</button><button class="bt" data-y="90">Lado</button><button class="bt" data-y="180">Costas</button><button class="bt" data-y="35">3/4</button><button class="bt" data-y="top">Topo</button><button class="bt" id="gira">Girar</button></div>
<div id="leg" hidden><i style="background:#46aa5a"></i>observado<i style="background:#e6aa3c"></i>inferido (espelho)<i style="background:#d25050"></i>desconhecido</div>
<p>Baixar: __LINKS__</p></div>
<script type="importmap">{"imports":{"three":"../_vendor/three/three.module.min.js"}}</script>
<script type="module">
import * as THREE from 'three';
import {OrbitControls} from '../_vendor/three/addons/controls/OrbitControls.js';
const el=document.getElementById('v');
const r=new THREE.WebGLRenderer({antialias:true});r.setPixelRatio(Math.min(2,devicePixelRatio));el.appendChild(r.domElement);
const cena=new THREE.Scene();cena.background=new THREE.Color(0xf4f2ee);
const cam=new THREE.PerspectiveCamera(32,1,1,10000);const ctl=new OrbitControls(cam,r.domElement);ctl.enableDamping=true;
cena.add(new THREE.HemisphereLight(0xffffff,0x8a8070,1.15));const sol=new THREE.DirectionalLight(0xffffff,1.1);sol.position.set(1,2,1.5);cena.add(sol);
function b64(s,T){const b=atob(s),u=new Uint8Array(b.length);for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);return new T(u.buffer)}
function geo(d){const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.BufferAttribute(b64(d.posicoes,Float32Array),3));
 g.setIndex(new THREE.BufferAttribute(b64(d.indices,Uint32Array),1));if(d.cores)g.setAttribute('color',new THREE.BufferAttribute(b64(d.cores,Uint8Array),3,true));
 g.computeVertexNormals();return g}
const [dc,de]=await Promise.all([fetch('modelo.visor.json').then(x=>x.json()),fetch('evidencia.visor.json').then(x=>x.json()).catch(()=>null)]);
const mc=new THREE.Mesh(geo(dc),new THREE.MeshStandardMaterial({vertexColors:!!dc.cores,color:dc.cores?0xffffff:0xcfcfd4,roughness:.6}));
const me=de?new THREE.Mesh(geo(de),new THREE.MeshStandardMaterial({vertexColors:true,roughness:.7})):null;
const fio=new THREE.Mesh(mc.geometry,new THREE.MeshBasicMaterial({color:0x55607a,wireframe:true}));
cena.add(mc);const caixa=new THREE.Box3().setFromObject(mc),c=caixa.getCenter(new THREE.Vector3()),t=caixa.getSize(new THREE.Vector3()).length();
ctl.target.copy(c);let girar=false;
function vista(y){const d=t*2.3;if(y==='top'){cam.position.set(c.x,c.y+d,c.z+0.001)}else{const a=y*Math.PI/180;cam.position.set(c.x+d*Math.sin(a)*Math.cos(.2),c.y+d*Math.sin(.2),c.z+d*Math.cos(a)*Math.cos(.2))}ctl.update()}
vista(35);
document.querySelectorAll('[data-y]').forEach(b=>b.onclick=()=>vista(b.dataset.y==='top'?'top':+b.dataset.y));
document.getElementById('gira').onclick=e=>{girar=!girar;e.target.classList.toggle('on',girar)};
document.querySelectorAll('[data-m]').forEach(b=>b.onclick=()=>{document.querySelectorAll('[data-m]').forEach(x=>x.classList.toggle('on',x===b));
 [mc,me,fio].forEach(m=>m&&cena.remove(m));cena.add(b.dataset.m==='ev'&&me?me:b.dataset.m==='fio'?fio:mc);document.getElementById('leg').hidden=b.dataset.m!=='ev'});
function tam(){const w=el.clientWidth,h=el.clientHeight;r.setSize(w,h);cam.aspect=w/h;cam.updateProjectionMatrix()}addEventListener('resize',tam);tam();
r.setAnimationLoop(()=>{if(girar){mc.rotation.y+=.01;fio.rotation.y=mc.rotation.y;if(me)me.rotation.y=mc.rotation.y}ctl.update();r.render(cena,cam)});
</script></body></html>
"""


def _vendor():
    dst = os.path.join(BASE, "_vendor", "three")
    if not os.path.isfile(os.path.join(dst, "three.module.min.js")) and os.path.isdir(VENDOR):
        shutil.copytree(VENDOR, dst, dirs_exist_ok=True)


def publicar(id_, titulo, original, malha, resumo_linhas, arquivos=None, malha_ev=None):
    """original: caminho ou imagem BGR. resumo_linhas: lista de frases (nota, medidas, evidência). arquivos: {rótulo: caminho}."""
    from . import modelagem as M
    id_ = M._nome_seguro(id_)[:60]
    pasta = os.path.join(BASE, id_)
    os.makedirs(pasta, exist_ok=True)
    _vendor()
    img = original if isinstance(original, np.ndarray) else cv2.imdecode(np.fromfile(original, np.uint8), cv2.IMREAD_COLOR)
    cv2.imencode(".png", img)[1].tofile(os.path.join(pasta, "entrada.png"))
    json.dump(malha.para_visor(), open(os.path.join(pasta, "modelo.visor.json"), "w", encoding="utf-8"))
    if malha_ev is not None:
        json.dump(malha_ev.para_visor(), open(os.path.join(pasta, "evidencia.visor.json"), "w", encoding="utf-8"))
    links = []
    for rot, cam in (arquivos or {}).items():
        if cam and os.path.isfile(cam):
            nome = os.path.basename(cam)
            shutil.copy2(cam, os.path.join(pasta, nome))
            links.append('<a href="%s" download>%s</a>' % (html.escape(nome), html.escape(rot)))
    resumo = "".join("<p>%s</p>" % html.escape(s) for s in resumo_linhas)
    pagina = VISOR.replace("__TITULO__", html.escape(titulo)).replace("__RESUMO__", resumo).replace("__LINKS__", " · ".join(links) or "—")
    open(os.path.join(pasta, "index.html"), "w", encoding="utf-8").write(pagina)
    item = dict(grupo=GRUPO, trabalho="_robos3d/" + id_, titulo=titulo, imagem="/saidas/_robos3d/%s/entrada.png" % id_,
                site="/saidas/_robos3d/%s/index.html" % id_, obs=" · ".join(resumo_linhas)[:600])
    json.dump(item, open(os.path.join(pasta, "item.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    _por_na_lista(item)
    return pasta


def _por_na_lista(item):
    """Põe (ou atualiza) o item na lista atual do aval, sem precisar remontar tudo."""
    arq = os.path.join(CIS_TESTE, "saidas", "_aval", "itens.json")
    if not os.path.isfile(arq):
        return
    L = json.load(open(arq, encoding="utf-8"))
    for i, it in enumerate(L):
        if it.get("trabalho") == item["trabalho"]:
            L[i] = dict(item, num=it["num"])
            break
    else:
        L.append(dict(item, num=max([it["num"] for it in L] or [0]) + 1))
    tmp = arq + ".tmp"
    json.dump(L, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, arq)

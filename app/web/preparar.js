// SCAN3D / Impressora 3D — aba PREPARAR E IMPRIMIR (Claude, 01/12/2026): mesa da impressora, peças, cortar e separar,
// ajustes de fatiamento (camadas, paredes, preenchimento e estrutura interna, suportes, saia/aba) e prévia camada a camada.
import * as THREE from 'three';
import {OrbitControls} from '/vendor/three/addons/controls/OrbitControls.js';

const $ = s => document.querySelector(s);
const api = async (rota, corpo) => {
  const r = await fetch(rota, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(corpo)});
  const j = await r.json(); if (j.erro) throw new Error(j.erro); return j;
};
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
function b64(s, T) { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return new T(u.buffer); }

const el = $('#vp');
const ren = new THREE.WebGLRenderer({antialias: true}); ren.setPixelRatio(Math.min(2, devicePixelRatio)); el.appendChild(ren.domElement);
const cena = new THREE.Scene(); cena.background = new THREE.Color(0x2b2d31);
const cam = new THREE.PerspectiveCamera(35, 1, 1, 20000); cam.position.set(260, 260, 320);
const ctl = new OrbitControls(cam, ren.domElement); ctl.enableDamping = true;
cena.add(new THREE.HemisphereLight(0xffffff, 0x888070, 1.1)); const sol = new THREE.DirectionalLight(0xffffff, .8); sol.position.set(1, 2, 1); cena.add(sol);
const gMesa = new THREE.Group(), gPecas = new THREE.Group(), gCam = new THREE.Group(); cena.add(gMesa, gPecas, gCam);
function tamanho() { const w = el.clientWidth, h = el.clientHeight; if (!w || !h) return; ren.setSize(w, h); cam.aspect = w / h; cam.updateProjectionMatrix(); }
new ResizeObserver(tamanho).observe(el);
ren.setAnimationLoop(() => { ctl.update(); ren.render(cena, cam); });

const S = {pecas: [], incluir: new Set(), previa: null, mesa: [220, 220, 250]};
function info(t, erro) { const m = $('#msgPrep'); m.textContent = t; m.classList.toggle('erro', !!erro); }

function mesa() {
  gMesa.clear(); const [x, y, z] = S.mesa;
  const placa = new THREE.Mesh(new THREE.BoxGeometry(x, 2, y), new THREE.MeshStandardMaterial({color: 0x45474d})); placa.position.set(0, -1, 0); gMesa.add(placa);
  const gr = new THREE.GridHelper(Math.max(x, y), Math.max(x, y) / 10, 0x6a6d74, 0x55585f); gr.position.y = 0.05; gMesa.add(gr);
  const caixa = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(x, z, y)), new THREE.LineBasicMaterial({color: 0x6a6d74})); caixa.position.y = z / 2; gMesa.add(caixa);
  ctl.target.set(0, z / 4, 0);
}

async function carregarPecas() {
  const t = await api('/api/blender', {op: 'todas'});
  S.pecas = t.todas || []; if (!S.incluir.size) S.pecas.forEach(p => S.incluir.add(p.nome));
  for (const n of [...S.incluir]) if (!S.pecas.find(p => p.nome === n)) S.incluir.delete(n);
  desenharPecas(); listar();
}

function desenharPecas() {
  gPecas.clear(); const ms = [];
  for (const p of S.pecas) {
    if (!S.incluir.has(p.nome)) continue;
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(b64(p.posicoes, Float32Array), 3)); g.setIndex(new THREE.BufferAttribute(b64(p.indices, Uint32Array), 1)); g.computeVertexNormals();
    ms.push(new THREE.Mesh(g, new THREE.MeshStandardMaterial({color: 0x7d8fb3, roughness: .6, transparent: true, opacity: S.previa ? .18 : 1})));
  }
  if (!ms.length) return;
  const caixa = new THREE.Box3(); ms.forEach(m => caixa.expandByObject(m));
  const c = caixa.getCenter(new THREE.Vector3());
  ms.forEach(m => { m.position.set(-c.x, -caixa.min.y, -c.z); gPecas.add(m); });
  const t = caixa.getSize(new THREE.Vector3());
  $('#tamPrep').textContent = `Tamanho de tudo junto: ${t.x.toFixed(1)} × ${t.z.toFixed(1)} × ${t.y.toFixed(1)} mm (L × P × A)` + (t.x > S.mesa[0] || t.z > S.mesa[1] || t.y > S.mesa[2] ? ' — NÃO CABE na mesa' : '');
}

function listar() {
  const por = {}; S.pecas.forEach(p => (por[p.camada] = por[p.camada] || []).push(p));
  $('#prepPecas').innerHTML = Object.entries(por).map(([c, ps]) => `<div class="cam"><b>${esc(c)}</b>` + ps.map(p =>
    `<label class="pec"><input type="checkbox" data-n="${esc(p.nome)}" ${S.incluir.has(p.nome) ? 'checked' : ''}> ${esc(p.nome)} <small>${p.n_faces} faces</small></label>`).join('') + '</div>').join('') || '<small>Nenhuma peça: faça no Modelar ou abra um arquivo.</small>';
  $('#prepPecas').querySelectorAll('input').forEach(i => i.onchange = () => { i.checked ? S.incluir.add(i.dataset.n) : S.incluir.delete(i.dataset.n); desenharPecas(); });
}

// 06/12: perfis de impressora (os mesmos números de scan3d/fatiador.py PERFIS)
const BLU3 = {mesa: [235, 235, 280], altura_camada: 0.2, primeira_camada: 0.2, largura_linha: 0.45, paredes: 3, camadas_topo: 5, camadas_base: 4,
  preenchimento: 15, padrao: 'grade', temp_bico: 205, temp_bico_primeira: 205, temp_mesa: 60, vel_parede: 40, vel_externa: 25, vel_preenchimento: 50,
  vel_primeira: 20, vel_viagem: 150, filamento: 1.75, salto_z: 0.2, purga: true, saia: true};
const PERFIS = {blu3_direct: {...BLU3, retracao: 1.5, vel_retracao: 35}, blu3_bowden: {...BLU3, retracao: 5, vel_retracao: 40},
  '': {mesa: [220, 220, 250], altura_camada: 0.2, primeira_camada: 0.24, largura_linha: 0.42, paredes: 2, camadas_topo: 4, camadas_base: 3, preenchimento: 15,
  padrao: 'giroide', temp_bico: 210, temp_bico_primeira: 210, temp_mesa: 60, vel_parede: 40, vel_externa: 40, vel_preenchimento: 60, vel_primeira: 20, vel_viagem: 150,
  filamento: 1.75, retracao: 1.0, vel_retracao: 35, salto_z: 0, purga: false, saia: true}};
function aplicarPerfil(id) {
  const p = PERFIS[id]; if (!p) return;
  for (const [k, v] of Object.entries(p)) {
    if (k === 'mesa') { $('#mesaX').value = v[0]; $('#mesaY').value = v[1]; $('#mesaZ').value = v[2]; S.mesa = [...v]; continue; }
    const i = document.querySelector(`[data-aj="${k}"]`); if (!i) continue;
    if (i.type === 'checkbox') i.checked = !!v; else i.value = v;
  }
  try { localStorage.setItem('scan3d_impressora', id); } catch (e) {}
  if (typeof mesa === 'function') { mesa(); desenharPecas(); }
}
$('#perfilImp').onchange = () => aplicarPerfil($('#perfilImp').value);
{ let salvo = 'blu3_direct'; try { const v = localStorage.getItem('scan3d_impressora'); if (v !== null && v in PERFIS) salvo = v; } catch (e) {}
  $('#perfilImp').value = salvo; setTimeout(() => aplicarPerfil(salvo), 0); }

function ajustes() {
  const a = {}; document.querySelectorAll('[data-aj]').forEach(i => { a[i.dataset.aj] = i.type === 'checkbox' ? i.checked : (isNaN(+i.value) || i.value === '' ? i.value : +i.value); });
  a.mesa = S.mesa; return a;
}

const CORES = [0xe06a4c, 0xd9a441, 0x5f9e6e, 0x6f8fb8, 0x9a7bb8, 0x8a8a8a];
function desenharPrevia(ate) {
  gCam.clear(); if (!S.previa) return;
  const pos = CORES.map(() => []); const [mx, my] = S.mesa;
  for (const [tipo, z, pts] of S.previa) {
    if (z > ate + 1e-6) continue;
    const arr = pos[tipo];
    for (let k = 0; k + 3 < pts.length; k += 2) arr.push(pts[k] - mx / 2, z, -(pts[k + 1] - my / 2), pts[k + 2] - mx / 2, z, -(pts[k + 3] - my / 2));
  }
  pos.forEach((arr, t) => { if (!arr.length || !$('#mostra' + t).checked) return; const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(arr, 3)); gCam.add(new THREE.LineSegments(g, new THREE.LineBasicMaterial({color: CORES[t]}))); });
}

$('#fatiarBt').onclick = async () => {
  const pecas = [...S.incluir]; if (!pecas.length) { info('Marque pelo menos uma peça.', true); return; }
  info('Fatiando... (camadas, paredes, preenchimento e suportes)');
  try {
    const r = await api('/api/fatiar', {pecas, ajustes: ajustes(), nome: pecas[0]});
    S.previa = r.previa; const zs = [...new Set(r.previa.map(p => p[1]))].sort((a, b) => a - b); S.zs = zs;
    $('#camSlider').max = zs.length - 1; $('#camSlider').value = zs.length - 1; $('#camSlider').disabled = false;
    desenharPecas(); desenharPrevia(zs[zs.length - 1]);
    const s = r.resumo;
    info(`Pronto: ${s.camadas} camadas · ${s.altura_mm} mm de altura · filamento ${s.filamento_m} m (${s.gramas} g) · tempo estimado ${Math.floor(s.tempo_min / 60)} h ${Math.round(s.tempo_min % 60)} min · fatiado em ${s.segundos_fatiando} s\nG-code: ${r.gcode}` + (r.previa_cortada ? '\n(prévia simplificada para caber na tela; o G-code tem todos os pontos)' : ''));
  } catch (e) { info(e.message, true); }
};
$('#camSlider').oninput = () => { const z = S.zs[+$('#camSlider').value]; $('#camZ').textContent = `camada ${+$('#camSlider').value + 1} · z = ${z.toFixed(2)} mm`; desenharPrevia(z); };
CORES.forEach((_, t) => $('#mostra' + t).onchange = () => $('#camSlider').oninput());
$('#mesaX').onchange = $('#mesaY').onchange = $('#mesaZ').onchange = () => { S.mesa = [+$('#mesaX').value, +$('#mesaY').value, +$('#mesaZ').value]; mesa(); desenharPecas(); };

// cortar, separar, deitar, escala: o Blender faz na peça marcada (ativa)
async function naPeca(d, msg) {
  const alvo = [...S.incluir][0]; if (!alvo) { info('Marque a peça.', true); return; }
  try { await api('/api/blender', {op: 'peca', acao: 'ativar', nome: alvo}); await api('/api/blender', d); S.previa = null; gCam.clear(); await carregarPecas(); info(msg + ': pronto (' + alvo + ').'); }
  catch (e) { info(e.message, true); }
}
$('#cortarAlt').onclick = () => {
  const p = S.pecas.find(x => x.nome === [...S.incluir][0]); if (!p) return; const pos = b64(p.posicoes, Float32Array); let mn = 1e9; for (let i = 1; i < pos.length; i += 3) mn = Math.min(mn, pos[i]);
  naPeca({op: 'cortar_plano', ponto: [0, mn + +$('#altCorte').value, 0], normal: [0, 1, 0], modo: 'separar'}, 'cortar na altura');
};
$('#separarSoltos').onclick = () => naPeca({op: 'separar', modo: 'soltos'}, 'separar pedaços soltos');
$('#deitar').onclick = () => naPeca({op: 'transformar_peca', girar: [90, 0, 0]}, 'deitar 90°');
$('#escalaPrep').onclick = () => { const f = +$('#escPct').value / 100; naPeca({op: 'transformar_peca', escala: [f, f, f]}, 'escala ' + $('#escPct').value + '%'); };
$('#recarregarPrep').onclick = () => carregarPecas().then(() => info('Peças do Modelar recarregadas.'));

export async function abrirPreparar() { tamanho(); mesa(); try { await carregarPecas(); } catch (e) { info('Não consegui ler as peças: ' + e.message, true); } }
window.SCAN3D_PREPARAR = {abrir: abrirPreparar};

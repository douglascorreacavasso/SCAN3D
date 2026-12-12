// SCAN3D — aba PUXAR (fácil): editor de massinha para a malha escaneada, no jeito do XODÓ (mãozinha, botões grandes,
// cores suaves). Pedido do doug 06/12: "editor infantil para puxar a malha antes de imprimir". Claude, 06/12/2026.
// Tudo roda na tela (three.js), sem Blender: puxar, empurrar, alisar, achatar, arrastar, inflar; espelho; desfazer.
import * as THREE from 'three';
import {OrbitControls} from '/vendor/three/addons/controls/OrbitControls.js';
import {mergeVertices} from '/vendor/three/addons/utils/BufferGeometryUtils.js';
import {STLExporter} from '/vendor/three/addons/exporters/STLExporter.js';

const $ = s => document.querySelector(s);
const api = async (rota, corpo) => {
  const r = await fetch(rota, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(corpo)});
  const j = await r.json(); if (j.erro) throw new Error(j.erro); return j;
};
const el = $('#vpux');
const ren = new THREE.WebGLRenderer({antialias: true}); ren.setPixelRatio(Math.min(2, devicePixelRatio)); el.appendChild(ren.domElement);
const cena = new THREE.Scene(); cena.background = new THREE.Color(0x2b2d31);
const cam = new THREE.PerspectiveCamera(35, 1, 1, 20000); cam.position.set(220, 180, 300);
const ctl = new OrbitControls(cam, ren.domElement); ctl.enableDamping = true;
ctl.mouseButtons = {LEFT: null, MIDDLE: THREE.MOUSE.PAN, RIGHT: THREE.MOUSE.ROTATE};   // esquerdo = mão; direito = girar
cena.add(new THREE.HemisphereLight(0xffffff, 0x9a8f80, 1.15)); const sol = new THREE.DirectionalLight(0xffffff, .9); sol.position.set(1, 2, 1.4); cena.add(sol);
const chao = new THREE.GridHelper(400, 20, 0x5a5d64, 0x3c3e44); cena.add(chao);
function tamanho() { const w = el.clientWidth, h = el.clientHeight; if (!w || !h) return; ren.setSize(w, h); cam.aspect = w / h; cam.updateProjectionMatrix(); }
new ResizeObserver(tamanho).observe(el);

const P = {malha: null, geo: null, viz: null, ferr: 'puxar', raio: 12, forca: .5, espelho: true, pilha: [], aperto: false, ultimo: null, base: null, alvo: null};
const anel = new THREE.Mesh(new THREE.RingGeometry(.92, 1, 48), new THREE.MeshBasicMaterial({color: 0xe0866a, transparent: true, opacity: .85, side: THREE.DoubleSide, depthTest: false}));
anel.renderOrder = 9; anel.visible = false; cena.add(anel);
function msg(t, erro) { const m = $('#msgPux'); m.textContent = t; m.classList.toggle('erro', !!erro); }

// ------------------------------------------------------------ carregar
function b64(s, T) { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return new T(u.buffer); }
function lerSTL(buf) {
  const dv = new DataView(buf), n = buf.byteLength >= 84 ? dv.getUint32(80, true) : 0;
  const pos = [];
  if (buf.byteLength === 84 + 50 * n) {
    for (let i = 0; i < n; i++) { const o = 84 + 50 * i + 12; for (let k = 0; k < 9; k++) pos.push(dv.getFloat32(o + 4 * k, true)); }
  } else {
    const txt = new TextDecoder().decode(buf), re = /vertex\s+([-+\d.eE]+)\s+([-+\d.eE]+)\s+([-+\d.eE]+)/g; let m;
    while ((m = re.exec(txt))) pos.push(+m[1], +m[2], +m[3]);
  }
  if (pos.length < 9) throw new Error('não consegui ler este STL');
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); return g;
}
function usar(g, nome) {
  g.deleteAttribute('normal'); g.deleteAttribute('uv');
  if (!g.index) g = mergeVertices(g, 1e-4);
  g.computeVertexNormals();
  if (P.malha) cena.remove(P.malha);
  P.geo = g; P.nome = nome || 'puxado'; P.pilha = [];
  const temCor = !!g.getAttribute('color');
  P.malha = new THREE.Mesh(g, new THREE.MeshStandardMaterial({color: temCor ? 0xffffff : 0xa9d8cf, vertexColors: temCor, roughness: .55, flatShading: false}));
  cena.add(P.malha);
  // vizinhos de cada ponto (para alisar)
  const idx = g.index.array, n = g.attributes.position.count, viz = Array.from({length: n}, () => new Set());
  for (let i = 0; i < idx.length; i += 3) { const a = idx[i], b = idx[i + 1], c = idx[i + 2]; viz[a].add(b).add(c); viz[b].add(a).add(c); viz[c].add(a).add(b); }
  P.viz = viz.map(s => Int32Array.from(s));
  g.computeBoundingBox(); const bb = g.boundingBox, c = bb.getCenter(new THREE.Vector3()), t = bb.getSize(new THREE.Vector3()).length() || 100;
  chao.position.y = bb.min.y; chao.scale.setScalar(t / 200); ctl.target.copy(c);
  cam.position.set(c.x + t * .9, c.y + t * .5, c.z + t * 1.3); ctl.update();
  P.raio = Math.max(2, Math.round(t * .06)); $('#raioPux').value = P.raio; $('#raioPuxN').textContent = P.raio + ' mm';
  msg(`Pronto: ${n} pontos. Botão esquerdo = mãozinha; botão direito = girar a vista; rodinha = zoom.`);
}
async function trazerUltimo() {
  const u = window.SCAN3D_ULTIMO; if (!u || !u.stl) { msg('Escaneie primeiro (aba 📷 Escanear) ou abra um arquivo STL.', true); return; }
  const r = await fetch(u.stl); usar(lerSTL(await r.arrayBuffer()), 'escaneado_puxado');
}
$('#puxUltimo').onclick = () => trazerUltimo().catch(e => msg(e.message, true));
$('#puxArq').onchange = async e => {
  const f = e.target.files[0]; if (!f) return;
  try { usar(lerSTL(await f.arrayBuffer()), f.name.replace(/\.[^.]+$/, '') + '_puxado'); } catch (er) { msg(er.message, true); }
};

// ------------------------------------------------------------ ferramentas
document.querySelectorAll('[data-pux]').forEach(b => b.onclick = () => {
  P.ferr = b.dataset.pux; document.querySelectorAll('[data-pux]').forEach(x => x.classList.toggle('on', x === b));
});
$('#raioPux').oninput = e => { P.raio = +e.target.value; $('#raioPuxN').textContent = P.raio + ' mm'; };
$('#forcaPux').oninput = e => { P.forca = +e.target.value; };
$('#espPux').onchange = e => { P.espelho = e.target.checked; };
function guardar() { if (!P.geo) return; P.pilha.push(P.geo.attributes.position.array.slice()); if (P.pilha.length > 30) P.pilha.shift(); }
$('#desfPux').onclick = () => {
  if (!P.pilha.length) { msg('Nada para desfazer.'); return; }
  P.geo.attributes.position.array.set(P.pilha.pop()); P.geo.attributes.position.needsUpdate = true; P.geo.computeVertexNormals(); msg('Desfeito.');
};

const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
function acerto(e) {
  if (!P.malha) return null;
  const r = ren.domElement.getBoundingClientRect();
  mouse.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  ray.setFromCamera(mouse, cam); const h = ray.intersectObject(P.malha, false)[0]; return h || null;
}
function pincel(centro, normal, delta) {
  const pos = P.geo.attributes.position, a = pos.array, nrm = P.geo.attributes.normal.array, R = P.raio, R2 = R * R;
  const centros = [[centro, normal, delta]];
  if (P.espelho) centros.push([new THREE.Vector3(-centro.x, centro.y, centro.z), new THREE.Vector3(-normal.x, normal.y, normal.z), delta ? new THREE.Vector3(-delta.x, delta.y, delta.z) : null]);
  const f = P.forca;
  for (const [c, n, d] of centros) {
    const sel = [], pesos = [];
    for (let i = 0; i < pos.count; i++) {
      const dx = a[3 * i] - c.x, dy = a[3 * i + 1] - c.y, dz = a[3 * i + 2] - c.z, q = dx * dx + dy * dy + dz * dz;
      if (q < R2) { const t = 1 - Math.sqrt(q) / R; sel.push(i); pesos.push(t * t * (3 - 2 * t)); }
    }
    if (!sel.length) continue;
    if (P.ferr === 'puxar' || P.ferr === 'empurrar') {
      const s = (P.ferr === 'puxar' ? 1 : -1) * f * R * .12;
      sel.forEach((i, k) => { a[3 * i] += n.x * s * pesos[k]; a[3 * i + 1] += n.y * s * pesos[k]; a[3 * i + 2] += n.z * s * pesos[k]; });
    } else if (P.ferr === 'inflar') {
      const s = f * R * .1;
      sel.forEach((i, k) => { a[3 * i] += nrm[3 * i] * s * pesos[k]; a[3 * i + 1] += nrm[3 * i + 1] * s * pesos[k]; a[3 * i + 2] += nrm[3 * i + 2] * s * pesos[k]; });
    } else if (P.ferr === 'alisar') {
      const novo = sel.map(i => { const v = P.viz[i]; let x = 0, y = 0, z = 0; for (const j of v) { x += a[3 * j]; y += a[3 * j + 1]; z += a[3 * j + 2]; } const m = v.length || 1; return [x / m, y / m, z / m]; });
      sel.forEach((i, k) => { const w = pesos[k] * Math.min(1, f * 1.6); for (let e = 0; e < 3; e++) a[3 * i + e] += (novo[k][e] - a[3 * i + e]) * w; });
    } else if (P.ferr === 'achatar') {
      // plano = média dos pontos tocados, virado para a média das normais: deixa a face RETA
      let cx = 0, cy = 0, cz = 0, nx = 0, ny = 0, nz = 0, W = 0;
      sel.forEach((i, k) => { const w = pesos[k]; cx += a[3 * i] * w; cy += a[3 * i + 1] * w; cz += a[3 * i + 2] * w; nx += nrm[3 * i] * w; ny += nrm[3 * i + 1] * w; nz += nrm[3 * i + 2] * w; W += w; });
      const pc = new THREE.Vector3(cx / W, cy / W, cz / W), pn = new THREE.Vector3(nx, ny, nz).normalize();
      sel.forEach((i, k) => { const d0 = (a[3 * i] - pc.x) * pn.x + (a[3 * i + 1] - pc.y) * pn.y + (a[3 * i + 2] - pc.z) * pn.z, w = pesos[k] * Math.min(1, f * 1.6); a[3 * i] -= pn.x * d0 * w; a[3 * i + 1] -= pn.y * d0 * w; a[3 * i + 2] -= pn.z * d0 * w; });
    } else if (P.ferr === 'arrastar' && d) {
      sel.forEach((i, k) => { a[3 * i] += d.x * pesos[k]; a[3 * i + 1] += d.y * pesos[k]; a[3 * i + 2] += d.z * pesos[k]; });
    }
  }
  pos.needsUpdate = true; P.geo.computeVertexNormals(); P.geo.computeBoundingSphere();
}
const plano = new THREE.Plane(), pt = new THREE.Vector3();
ren.domElement.addEventListener('pointerdown', e => {
  if (e.button !== 0) return; const h = acerto(e); if (!h) return;
  e.preventDefault(); ren.domElement.setPointerCapture(e.pointerId); guardar(); P.aperto = true;
  P.ultimo = h.point.clone(); P.normal = h.face.normal.clone().transformDirection(P.malha.matrixWorld);
  plano.setFromNormalAndCoplanarPoint(cam.getWorldDirection(new THREE.Vector3()).negate(), h.point);
  if (P.ferr !== 'arrastar') pincel(h.point, P.normal, null);
});
ren.domElement.addEventListener('pointermove', e => {
  const h = acerto(e);
  if (h) { anel.visible = true; anel.position.copy(h.point); anel.scale.setScalar(P.raio); anel.lookAt(h.point.clone().add(h.face.normal)); ren.domElement.style.cursor = 'grab'; }
  else { anel.visible = false; ren.domElement.style.cursor = 'default'; }
  if (!P.aperto) return;
  ren.domElement.style.cursor = 'grabbing';
  if (P.ferr === 'arrastar') {
    const r = ren.domElement.getBoundingClientRect(); mouse.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(mouse, cam); if (ray.ray.intersectPlane(plano, pt)) { const d = pt.clone().sub(P.ultimo); pincel(P.ultimo, P.normal, d); P.ultimo.copy(pt); }
  } else if (h && h.point.distanceTo(P.ultimo) > P.raio * .25) { P.ultimo.copy(h.point); pincel(h.point, h.face.normal.clone().transformDirection(P.malha.matrixWorld), null); }
});
addEventListener('pointerup', () => { P.aperto = false; });

// ------------------------------------------------------------ salvar e imprimir
function stlBase64() {
  const txt = new STLExporter().parse(P.malha, {binary: true});
  const u = new Uint8Array(txt.buffer || txt); let s = '';
  for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode.apply(null, u.subarray(i, i + 32768));
  return btoa(s);
}
$('#baixarPux').onclick = () => {
  if (!P.malha) return; const b = new Blob([new STLExporter().parse(P.malha, {binary: true})], {type: 'model/stl'});
  const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = P.nome + '.stl'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 3000);
};
$('#imprimirPux').onclick = async () => {
  if (!P.malha) { msg('Nada para mandar ainda.', true); return; }
  msg('Mandando para a impressora...');
  try { await api('/api/blender_importar', {dados: stlBase64(), extensao: 'stl', nome: P.nome, camada: 'Puxados'}); $('#abaPreparar').click(); }
  catch (e) { msg(e.message, true); }
};
ren.setAnimationLoop(() => { ctl.update(); ren.render(cena, cam); });
window.SCAN3D_PUXAR = {abrir() { tamanho(); if (!P.malha && window.SCAN3D_ULTIMO && window.SCAN3D_ULTIMO.stl) trazerUltimo().catch(() => {}); }};

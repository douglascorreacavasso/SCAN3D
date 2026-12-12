// SCAN3D — aba MODELAR estilo Blender (Claude, 01/12/2026). O Blender 2.93 roda por trás (bmesh): esta tela seleciona,
// move/gira/escala com eixo e edição proporcional, e manda as ferramentas e modificadores para ele.
// Atalhos iguais aos do Blender: Tab (objeto/edição), 1/2/3 (vértice/aresta/face), A (tudo), B (caixa), G/R/S (+X/Y/Z, número,
// Enter/clique confirma, Esc/botão direito cancela), O (proporcional, roda do mouse muda o raio), E (extrudar), I (inset),
// Ctrl+B (chanfro), Ctrl+R (corte em laço), F (preencher), M (mesclar), X (apagar), Shift+D (duplicar), P (separar),
// Ctrl+J (juntar), Ctrl+Z / Ctrl+Shift+Z (desfazer/refazer).
import * as THREE from 'three';
import {OrbitControls} from '/vendor/three/addons/controls/OrbitControls.js';

const $ = s => document.querySelector(s);
const api = async (rota, corpo) => {
  const r = await fetch(rota, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(corpo)});
  const j = await r.json(); if (j.erro) throw new Error(j.erro); return j;
};
const bl = d => api('/api/blender', d);
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
function b64(s, T) { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return new T(u.buffer); }

// ------------------------------------------------------------------ cena
const el = $('#vm');
const ren = new THREE.WebGLRenderer({antialias: true}); ren.setPixelRatio(Math.min(2, devicePixelRatio)); el.appendChild(ren.domElement);
const cena = new THREE.Scene(); cena.background = new THREE.Color(0x2b2d31);
const cam = new THREE.PerspectiveCamera(35, 1, 0.5, 20000); cam.position.set(120, 100, 160);
const ctl = new OrbitControls(cam, ren.domElement); ctl.enableDamping = true;
cena.add(new THREE.HemisphereLight(0xffffff, 0x555560, 1.1)); const sol = new THREE.DirectionalLight(0xffffff, 0.9); sol.position.set(1, 2, 1.4); cena.add(sol);
const grade = new THREE.GridHelper(400, 40, 0x6a6c74, 0x4a4c52); cena.add(grade);
const eixos = new THREE.AxesHelper(30); cena.add(eixos);
function tamanho() { const w = el.clientWidth, h = el.clientHeight; if (!w || !h) return; ren.setSize(w, h); cam.aspect = w / h; cam.updateProjectionMatrix(); }
addEventListener('resize', tamanho); new ResizeObserver(tamanho).observe(el);
ren.setAnimationLoop(() => { ctl.update(); ren.render(cena, cam); });

// ------------------------------------------------------------------ estado
const E = {modo: 'objeto', selModo: 'f', sel: {v: new Set(), e: new Set(), f: new Set()}, prop: false, raio: 20,
  malha: null, outras: {}, pecas: [], ativo: null, ocultas: new Set(), transf: null, tracado: [], desenhando: false};
const grupoAtivo = new THREE.Group(); const grupoOutras = new THREE.Group(); const grupoSel = new THREE.Group(); const grupoTracado = new THREE.Group();
cena.add(grupoAtivo, grupoOutras, grupoSel, grupoTracado);
const MAT = new THREE.MeshStandardMaterial({color: 0xcfd6de, roughness: .65, flatShading: true, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1});
const MAT_OUTRA = new THREE.MeshStandardMaterial({color: 0x8d9099, roughness: .8, flatShading: true, transparent: true, opacity: .55});

function info(t, erro) { const m = $('#msgMod'); m.textContent = t; m.classList.toggle('erro', !!erro); }

function lerMalha(m) {
  const pos = b64(m.posicoes, Float32Array), idx = b64(m.indices, Uint32Array), fdt = b64(m.face_de_tri, Uint32Array), ar = b64(m.arestas, Uint32Array);
  const nv = pos.length / 3, faceVerts = new Map(), arMap = new Map();
  for (let t = 0; t < fdt.length; t++) { const f = fdt[t]; let s = faceVerts.get(f); if (!s) faceVerts.set(f, s = new Set()); s.add(idx[3 * t]); s.add(idx[3 * t + 1]); s.add(idx[3 * t + 2]); }
  for (let k = 0; k < ar.length / 2; k++) { const a = ar[2 * k], b = ar[2 * k + 1]; arMap.set(Math.min(a, b) * (nv + 1) + Math.max(a, b), k); }
  return {nome: m.nome, pos, idx, fdt, ar, nv, faceVerts, arMap, camada: m.camada, nf: m.n_faces};
}

function geometria(M) {
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(M.pos, 3)); g.setIndex(new THREE.BufferAttribute(M.idx, 1)); g.computeVertexNormals(); return g;
}

function desenharAtivo() {
  grupoAtivo.clear();
  const M = E.malha; if (!M || E.ocultas.has(M.nome)) { desenharSel(); return; }
  const g = geometria(M); M.geo = g;
  const malha = new THREE.Mesh(g, MAT); malha.name = 'ativo'; grupoAtivo.add(malha);
  if (E.modo === 'edicao') {
    const lg = new THREE.BufferGeometry(); lg.setAttribute('position', g.getAttribute('position')); lg.setIndex(new THREE.BufferAttribute(M.ar, 1));
    grupoAtivo.add(new THREE.LineSegments(lg, new THREE.LineBasicMaterial({color: 0x15161a})));
    if (E.selModo === 'v') grupoAtivo.add(new THREE.Points(g, new THREE.PointsMaterial({color: 0x101010, size: 4, sizeAttenuation: false})));
  } else {
    const lg = new THREE.EdgesGeometry(g, 25); grupoAtivo.add(new THREE.LineSegments(lg, new THREE.LineBasicMaterial({color: 0xf0a040})));
  }
  desenharSel();
}

function desenharOutras() {
  grupoOutras.clear();
  for (const [n, M] of Object.entries(E.outras)) {
    if (n === E.ativo || E.ocultas.has(n)) continue;
    const m = new THREE.Mesh(geometria(M), MAT_OUTRA); m.userData.nome = n; grupoOutras.add(m);
  }
}

function desenharSel() {
  grupoSel.clear(); const M = E.malha; if (!M || E.modo !== 'edicao') return;
  const pos = M.pos;
  if (E.sel.f.size) {
    const tri = []; for (let t = 0; t < M.fdt.length; t++) if (E.sel.f.has(M.fdt[t])) tri.push(M.idx[3 * t], M.idx[3 * t + 1], M.idx[3 * t + 2]);
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setIndex(tri);
    grupoSel.add(new THREE.Mesh(g, new THREE.MeshBasicMaterial({color: 0xf09030, transparent: true, opacity: .45, side: THREE.DoubleSide, depthTest: true, polygonOffset: true, polygonOffsetFactor: -1})));
  }
  const vsel = selecionadosV();
  if (E.sel.e.size || E.sel.f.size) {
    const li = []; for (let k = 0; k < M.ar.length / 2; k++) { const a = M.ar[2 * k], b = M.ar[2 * k + 1]; if (E.sel.e.has(k) || (E.sel.f.size && vsel.has(a) && vsel.has(b))) li.push(a, b); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setIndex(li);
    grupoSel.add(new THREE.LineSegments(g, new THREE.LineBasicMaterial({color: 0xffb040})));
  }
  if (E.sel.v.size) {
    const p = []; for (const i of E.sel.v) p.push(pos[3 * i], pos[3 * i + 1], pos[3 * i + 2]);
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
    grupoSel.add(new THREE.Points(g, new THREE.PointsMaterial({color: 0xffa020, size: 7, sizeAttenuation: false, depthTest: false})));
  }
  $('#contSel').textContent = `${E.sel.v.size} vért. · ${E.sel.e.size} arestas · ${E.sel.f.size} faces`;
}

function selecionadosV() {
  const M = E.malha, s = new Set(E.sel.v); if (!M) return s;
  for (const k of E.sel.e) { s.add(M.ar[2 * k]); s.add(M.ar[2 * k + 1]); }
  for (const f of E.sel.f) for (const v of M.faceVerts.get(f) || []) s.add(v);
  return s;
}

function limparSel() { E.sel.v.clear(); E.sel.e.clear(); E.sel.f.clear(); }

async function aplicarResposta(r, manterSel) {
  if (r.cena) { E.pecas = r.cena.pecas; E.ativo = r.cena.ativo; $('#desf').disabled = !r.cena.desfazer; $('#refz').disabled = !r.cena.refazer; }
  if (r.todas) r.todas.forEach(m => { E.outras[m.nome] = lerMalha(m); });
  if (r.malha) { E.malha = lerMalha(r.malha); E.outras[E.malha.nome] = E.malha; }
  else if (!E.ativo) E.malha = null;
  else if (E.outras[E.ativo]) E.malha = E.outras[E.ativo];
  if (!manterSel) limparSel();
  if (r.selecao) { limparSel(); (r.selecao.faces || []).forEach(f => E.sel.f.add(f)); if (!(r.selecao.faces || []).length) (r.selecao.verts || []).forEach(v => E.sel.v.add(v)); }
  const nomes = new Set(E.pecas.map(p => p.nome));
  for (const n of Object.keys(E.outras)) if (!nomes.has(n)) delete E.outras[n];
  const faltam = E.pecas.filter(p => p.nome !== E.ativo && !E.outras[p.nome]);
  if (faltam.length || r.refrescar) { try { const t = await bl({op: 'todas'}); (t.todas || []).forEach(m => { E.outras[m.nome] = lerMalha(m); }); } catch (e) { } }
  desenharAtivo(); desenharOutras(); listarPecas();
}

async function fazer(d, msg, manterSel) {
  info((msg || d.op) + '...');
  try { const r = await bl(d); if (['desfazer', 'refazer', 'juntar', 'separar', 'cortar_plano'].includes(d.op)) r.refrescar = true; await aplicarResposta(r, manterSel); info((msg || d.op) + ': pronto. ' + (r.malha ? `${r.malha.n_vertices} vértices, ${r.malha.n_faces} faces` : ''));
    return r; } catch (e) { info(e.message, true); throw e; }
}
function selDict() { return {verts: [...E.sel.v], arestas: [...E.sel.e], faces: [...E.sel.f]}; }

// ------------------------------------------------------------------ peças e camadas
function listarPecas() {
  const por = {}; E.pecas.forEach(p => (por[p.camada] = por[p.camada] || []).push(p));
  $('#pecasLista').innerHTML = Object.entries(por).map(([c, ps]) => `<div class="cam"><b>${esc(c)}</b>` + ps.map(p =>
    `<div class="pec ${p.nome === E.ativo ? 'on' : ''}" data-n="${esc(p.nome)}"><span class="olho" data-o="${esc(p.nome)}">${E.ocultas.has(p.nome) ? '🚫' : '👁'}</span>
     <span class="nm">${esc(p.nome)}</span><small>${p.faces} faces</small></div>`).join('') + '</div>').join('') || '<small>Nenhuma peça. Use “Adicionar”.</small>';
  $('#pecasLista').querySelectorAll('.pec').forEach(d => {
    d.onclick = e => { if (e.target.dataset.o) return; fazer({op: 'peca', acao: 'ativar', nome: d.dataset.n}, 'ativar peça'); };
    d.ondblclick = () => { const novo = prompt('Novo nome da peça', d.dataset.n); if (novo && novo !== d.dataset.n) fazer({op: 'peca', acao: 'renomear', nome: d.dataset.n, novo}, 'renomear'); };
  });
  $('#pecasLista').querySelectorAll('.olho').forEach(o => o.onclick = () => { const n = o.dataset.o; E.ocultas.has(n) ? E.ocultas.delete(n) : E.ocultas.add(n); listarPecas(); desenharAtivo(); desenharOutras(); });
  const opts = E.pecas.filter(p => p.nome !== E.ativo).map(p => `<option>${esc(p.nome)}</option>`).join('');
  $('#modCom').innerHTML = opts || '<option value="">(precisa de outra peça)</option>';
}
$('#camadaPeca').onchange = () => E.ativo && fazer({op: 'peca', acao: 'camada', nome: E.ativo, camada: $('#camadaPeca').value}, 'mudar camada');
$('#apagarPeca').onclick = () => E.ativo && confirm('Apagar a peça ' + E.ativo + '? (Ctrl+Z desfaz)') && fazer({op: 'peca', acao: 'apagar', nome: E.ativo}, 'apagar peça');

// ------------------------------------------------------------------ adicionar e importar
$('#addForma').onclick = () => fazer({op: 'novo', forma: $('#formaNova').value, tamanho: +$('#tamNova').value || 40}, 'adicionar ' + $('#formaNova').value);
$('#arqMod').onchange = async e => {
  const f = e.target.files[0]; if (!f) return; const ext = f.name.split('.').pop().toLowerCase();
  const dados = await new Promise(ok => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(f); });
  info('abrindo ' + f.name + '...');
  try { await aplicarResposta(await api('/api/blender_importar', {dados, extensao: ext, nome: f.name.replace(/\.[^.]+$/, '')})); info('aberto: ' + f.name); } catch (er) { info(er.message, true); }
};
$('#trazerUltimo').onclick = async () => {
  const u = window.SCAN3D_ULTIMO; if (!u || !u.stl) { info('Faça primeiro um 3D na aba Foto → 3D ou Vídeo → 3D.', true); return; }
  try { await aplicarResposta(await api('/api/blender_importar', {de_saida: u.stl, extensao: 'stl', nome: 'escaneado', camada: 'Escaneados'})); info('trouxe o último 3D escaneado'); } catch (er) { info(er.message, true); }
};

// ------------------------------------------------------------------ modos
function setModo(m) { E.modo = m; document.querySelectorAll('[data-modo]').forEach(b => b.classList.toggle('on', b.dataset.modo === m)); $('#ferrEdicao').style.opacity = m === 'edicao' ? 1 : .45; limparSel(); desenharAtivo(); }
function setSelModo(s) { E.selModo = s; document.querySelectorAll('[data-sm]').forEach(b => b.classList.toggle('on', b.dataset.sm === s)); limparSel(); desenharAtivo(); }
document.querySelectorAll('[data-modo]').forEach(b => b.onclick = () => setModo(b.dataset.modo));
document.querySelectorAll('[data-sm]').forEach(b => b.onclick = () => { if (E.modo !== 'edicao') setModo('edicao'); setSelModo(b.dataset.sm); });
$('#propBt').onclick = () => { E.prop = !E.prop; $('#propBt').classList.toggle('on', E.prop); };
$('#desf').onclick = () => fazer({op: 'desfazer'}, 'desfazer');
$('#refz').onclick = () => fazer({op: 'refazer'}, 'refazer');

// ------------------------------------------------------------------ seleção por clique e caixa
const ray = new THREE.Raycaster(); const mouse = new THREE.Vector2();
function noMouse(e) { const r = ren.domElement.getBoundingClientRect(); mouse.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1); return r; }
function pick(e) {
  noMouse(e); ray.setFromCamera(mouse, cam);
  const alvo = grupoAtivo.children.find(o => o.name === 'ativo');
  if (E.modo === 'objeto') {
    const hits = ray.intersectObjects([...(alvo ? [alvo] : []), ...grupoOutras.children]);
    if (hits.length && hits[0].object.userData.nome) fazer({op: 'peca', acao: 'ativar', nome: hits[0].object.userData.nome}, 'ativar peça');
    return;
  }
  if (!alvo) return; const h = ray.intersectObject(alvo)[0]; const M = E.malha;
  if (!e.shiftKey) limparSel();
  if (!h) { desenharSel(); return; }
  const t = h.faceIndex, f = M.fdt[t], tri = [M.idx[3 * t], M.idx[3 * t + 1], M.idx[3 * t + 2]];
  const P = i => new THREE.Vector3(M.pos[3 * i], M.pos[3 * i + 1], M.pos[3 * i + 2]);
  const alterna = (s, k) => s.has(k) && e.shiftKey ? s.delete(k) : s.add(k);
  if (E.selModo === 'f') alterna(E.sel.f, f);
  else if (E.selModo === 'v') { let best = tri[0], d = 1e9; for (const i of tri) { const dd = P(i).distanceTo(h.point); if (dd < d) { d = dd; best = i; } } alterna(E.sel.v, best); }
  else {
    const vs = [...(M.faceVerts.get(f) || tri)]; let best = null, d = 1e9;
    for (let a = 0; a < vs.length; a++) for (let b = a + 1; b < vs.length; b++) {
      const k = M.arMap.get(Math.min(vs[a], vs[b]) * (M.nv + 1) + Math.max(vs[a], vs[b])); if (k === undefined) continue;
      const l = new THREE.Line3(P(vs[a]), P(vs[b])), q = new THREE.Vector3(); l.closestPointToPoint(h.point, true, q); const dd = q.distanceTo(h.point);
      if (dd < d) { d = dd; best = k; }
    }
    if (best !== null) alterna(E.sel.e, best);
  }
  desenharSel();
}
let caixa = null, baixo = null;
ren.domElement.addEventListener('pointerdown', e => {
  if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();
  if (E.transf) { if (e.button === 0) confirmarTransf(); else cancelarTransf(); e.preventDefault(); return; }
  if (E.desenhando && e.button === 0) { addPontoTracado(e); return; }
  if (caixa) { caixa.ini = [e.clientX, e.clientY]; e.preventDefault(); ctl.enabled = false; return; }
  baixo = [e.clientX, e.clientY];
});
ren.domElement.addEventListener('pointerup', e => {
  if (caixa && caixa.ini) { terminarCaixa(e); return; }
  if (baixo && Math.hypot(e.clientX - baixo[0], e.clientY - baixo[1]) < 4 && e.button === 0) pick(e); baixo = null;
});
ren.domElement.addEventListener('contextmenu', e => e.preventDefault());
function iniciarCaixa() { if (E.modo !== 'edicao') return; caixa = {div: document.createElement('div')}; caixa.div.className = 'caixaSel'; el.appendChild(caixa.div); info('Arraste a caixa de seleção (Shift soma).'); }
addEventListener('pointermove', e => {
  if (caixa && caixa.ini) { const r = el.getBoundingClientRect(); const [x0, y0] = caixa.ini; Object.assign(caixa.div.style, {left: Math.min(x0, e.clientX) - r.left + 'px', top: Math.min(y0, e.clientY) - r.top + 'px', width: Math.abs(e.clientX - x0) + 'px', height: Math.abs(e.clientY - y0) + 'px'}); }
  if (E.transf) moverTransf(e);
});
function terminarCaixa(e) {
  const r = ren.domElement.getBoundingClientRect(); const [x0, y0] = caixa.ini; const xa = Math.min(x0, e.clientX), xb = Math.max(x0, e.clientX), ya = Math.min(y0, e.clientY), yb = Math.max(y0, e.clientY);
  caixa.div.remove(); caixa = null; ctl.enabled = true; const M = E.malha; if (!M) return;
  if (!e.shiftKey) limparSel();
  const dentro = new Uint8Array(M.nv); const v = new THREE.Vector3();
  for (let i = 0; i < M.nv; i++) { v.set(M.pos[3 * i], M.pos[3 * i + 1], M.pos[3 * i + 2]).project(cam); const sx = r.left + (v.x + 1) / 2 * r.width, sy = r.top + (1 - v.y) / 2 * r.height; dentro[i] = sx >= xa && sx <= xb && sy >= ya && sy <= yb && v.z < 1; }
  if (E.selModo === 'v') { for (let i = 0; i < M.nv; i++) if (dentro[i]) E.sel.v.add(i); }
  else if (E.selModo === 'e') { for (let k = 0; k < M.ar.length / 2; k++) if (dentro[M.ar[2 * k]] && dentro[M.ar[2 * k + 1]]) E.sel.e.add(k); }
  else for (const [f, vs] of M.faceVerts) if ([...vs].every(i => dentro[i])) E.sel.f.add(f);
  desenharSel();
}
function selecionarTudo() {
  const M = E.malha; if (!M) return; const algo = E.sel.v.size + E.sel.e.size + E.sel.f.size; limparSel();
  if (!algo) { if (E.selModo === 'v') for (let i = 0; i < M.nv; i++) E.sel.v.add(i); else if (E.selModo === 'e') for (let k = 0; k < M.ar.length / 2; k++) E.sel.e.add(k); else for (const f of M.faceVerts.keys()) E.sel.f.add(f); }
  desenharSel();
}

// ------------------------------------------------------------------ mover / girar / escalar (G R S)
function centroSel(vs) { const c = new THREE.Vector3(); let n = 0; const M = E.malha; for (const i of vs) { c.x += M.pos[3 * i]; c.y += M.pos[3 * i + 1]; c.z += M.pos[3 * i + 2]; n++; } return n ? c.divideScalar(n) : c; }
function normalSel() {
  const M = E.malha, n = new THREE.Vector3(), a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  for (let t = 0; t < M.fdt.length; t++) if (E.sel.f.has(M.fdt[t])) {
    const i = M.idx[3 * t], j = M.idx[3 * t + 1], k = M.idx[3 * t + 2];
    a.fromArray(M.pos, 3 * i); b.fromArray(M.pos, 3 * j); c.fromArray(M.pos, 3 * k); n.add(b.sub(a).cross(c.sub(a)));
  }
  return n.lengthSq() ? n.normalize() : new THREE.Vector3(0, 1, 0);
}
function iniciarTransf(tipo, eixoNormal) {
  const M = E.malha; if (!M) return;
  let vs;
  if (E.modo === 'edicao') { vs = selecionadosV(); if (!vs.size) { info('Selecione algo antes (clique, Shift+clique, A ou B).', true); return; } }
  else vs = new Set([...Array(M.nv).keys()]);
  const centro = centroSel(vs), orig = Float32Array.from(M.pos);
  const pesos = new Map(); vs.forEach(i => pesos.set(i, 1));
  E.transf = {tipo, vs, centro, orig, pesos, eixo: eixoNormal ? 'n' : null, normal: eixoNormal || null, num: '', m0: null, valor: 0};
  recalcPesos();
  info({g: 'Mover', r: 'Girar', s: 'Escalar'}[tipo] + ': mexa o mouse; X/Y/Z trava o eixo; digite um número; Enter ou clique confirma; Esc cancela.' + (E.prop ? ' Proporcional ligado (roda do mouse muda o raio).' : ''));
}
function recalcPesos() {
  const T = E.transf, M = E.malha; if (!T) return;
  for (const k of [...T.pesos.keys()]) if (!T.vs.has(k)) T.pesos.delete(k);
  if (E.prop && E.modo === 'edicao') {
    const sel = [...T.vs].map(i => new THREE.Vector3().fromArray(T.orig, 3 * i)); const p = new THREE.Vector3();
    for (let i = 0; i < M.nv; i++) { if (T.vs.has(i)) continue; p.fromArray(T.orig, 3 * i); let d = 1e9; for (const s of sel) { const dd = p.distanceTo(s); if (dd < d) d = dd; if (d < 1e-6) break; }
      if (d < E.raio) { const x = 1 - d / E.raio; T.pesos.set(i, x * x * (3 - 2 * x)); } }
  }
}
function vetEixo(T) { return T.eixo === 'n' ? T.normal.clone() : T.eixo === 'x' ? new THREE.Vector3(1, 0, 0) : T.eixo === 'y' ? new THREE.Vector3(0, 1, 0) : T.eixo === 'z' ? new THREE.Vector3(0, 0, 1) : null; }
function moverTransf(e) {
  const T = E.transf; const r = noMouse(e); if (!T.m0) { T.m0 = [e.clientX, e.clientY]; return; }
  const c2 = T.centro.clone().project(cam); const cx = r.left + (c2.x + 1) / 2 * r.width, cy = r.top + (1 - c2.y) / 2 * r.height;
  if (T.tipo === 'g') {
    const dist = cam.position.distanceTo(T.centro), esc = 2 * dist * Math.tan(cam.fov * Math.PI / 360) / r.height;
    const dx = (e.clientX - T.m0[0]) * esc, dy = -(e.clientY - T.m0[1]) * esc;
    const dir = new THREE.Vector3(); cam.getWorldDirection(dir); const dirX = new THREE.Vector3().crossVectors(dir, cam.up).normalize(); const dirY = new THREE.Vector3().crossVectors(dirX, dir).normalize();
    let mv = dirX.multiplyScalar(dx).add(dirY.multiplyScalar(dy)); const ax = vetEixo(T); if (ax) mv = ax.multiplyScalar(mv.dot(ax));
    T.vetor = mv; T.valor = ax ? mv.length() * Math.sign(mv.dot(vetEixo(T))) : mv.length();
  } else if (T.tipo === 'r') {
    const a0 = Math.atan2(T.m0[1] - cy, T.m0[0] - cx), a1 = Math.atan2(e.clientY - cy, e.clientX - cx); T.valor = -(a1 - a0) * 180 / Math.PI;
  } else { const d0 = Math.hypot(T.m0[0] - cx, T.m0[1] - cy) || 1; T.valor = Math.hypot(e.clientX - cx, e.clientY - cy) / d0; }
  if (T.num) T.valor = parseFloat(T.num) || 0;
  aplicarTransf();
}
function matTransf() {
  const T = E.transf, ax = vetEixo(T); const M4 = new THREE.Matrix4();
  if (T.tipo === 'g') { const v = T.num ? (ax || new THREE.Vector3(1, 0, 0)).multiplyScalar(T.valor) : (T.vetor || new THREE.Vector3()); return {tipo: 'g', v}; }
  if (T.tipo === 'r') { const eixo = ax || (() => { const d = new THREE.Vector3(); cam.getWorldDirection(d); return d.negate(); })(); return {tipo: 'r', q: new THREE.Quaternion().setFromAxisAngle(eixo, T.valor * Math.PI / 180), eixo}; }
  const s = T.valor; const sv = ax ? new THREE.Vector3(1, 1, 1).add(ax.clone().multiplyScalar(s - 1)) : new THREE.Vector3(s, s, s); return {tipo: 's', sv};
}
function aplicarTransf() {
  const T = E.transf, M = E.malha, op = matTransf(); const p = new THREE.Vector3();
  for (const [i, w] of T.pesos) {
    p.fromArray(T.orig, 3 * i);
    let q;
    if (op.tipo === 'g') q = p.clone().add(op.v.clone().multiplyScalar(w));
    else if (op.tipo === 'r') { const r = p.clone().sub(T.centro).applyQuaternion(op.q).add(T.centro); q = p.clone().lerp(r, w); }
    else { const r = p.clone().sub(T.centro).multiply(op.sv).add(T.centro); q = p.clone().lerp(r, w); }
    M.pos[3 * i] = q.x; M.pos[3 * i + 1] = q.y; M.pos[3 * i + 2] = q.z;
  }
  if (M.geo) { M.geo.attributes.position.needsUpdate = true; M.geo.computeVertexNormals(); M.geo.computeBoundingSphere(); }
  desenharSel();
  $('#contSel').textContent = `${{g: 'Mover', r: 'Girar', s: 'Escalar'}[T.tipo]} ${T.eixo ? '(' + (T.eixo === 'n' ? 'normal' : T.eixo.toUpperCase()) + ') ' : ''}${T.valor.toFixed(2)}${T.tipo === 'r' ? '°' : T.tipo === 'g' ? ' mm' : '×'}`;
}
async function confirmarTransf() {
  const T = E.transf; E.transf = null; const M = E.malha;
  if (E.modo === 'objeto') {
    const op = matTransf(); M.pos.set(T.orig);
    if (op.tipo === 'g') await fazer({op: 'transformar_peca', mover: [op.v.x, op.v.y, op.v.z]}, 'mover peça');
    else if (op.tipo === 's') await fazer({op: 'transformar_peca', escala: [op.sv.x, op.sv.y, op.sv.z]}, 'escalar peça');
    else { const ax = vetEixo(T) || new THREE.Vector3(0, 1, 0); const g = [ax.x * T.valor, ax.y * T.valor, ax.z * T.valor]; await fazer({op: 'transformar_peca', girar: g}, 'girar peça'); }
    return;
  }
  const verts = [...T.pesos.keys()]; const pos = verts.map(i => [M.pos[3 * i], M.pos[3 * i + 1], M.pos[3 * i + 2]]);
  await fazer({op: 'posicoes', verts, posicoes: pos}, {g: 'mover', r: 'girar', s: 'escalar'}[T.tipo], true);
}
function cancelarTransf() { const T = E.transf; E.transf = null; E.malha.pos.set(T.orig); desenharAtivo(); info('cancelado'); }

// ------------------------------------------------------------------ ferramentas (painel e atalhos)
const P = id => parseFloat($(id).value);
const FERR = {
  extrudar: async () => { const r = await fazer({op: 'extrudar', ...selDict(), distancia: 0, individual: $('#extInd').checked}, 'extrudar', false); if (r && r.selecao) { setTimeout(() => iniciarTransf('g', E.sel.f.size ? normalSel() : null), 30); } },
  inset: () => fazer({op: 'inset', ...selDict(), espessura: P('#insEsp'), profundidade: P('#insProf'), individual: $('#insInd').checked}, 'inset'),
  chanfro: () => fazer({op: 'bevel', ...selDict(), largura: P('#bevLarg'), segmentos: P('#bevSeg'), perfil: P('#bevPerf')}, 'chanfro'),
  loop: () => fazer({op: 'loop_cut', ...selDict(), cortes: P('#loopN')}, 'corte em laço'),
  subdividir: () => fazer({op: 'subdividir', ...selDict(), cortes: P('#subN'), suave: P('#subSuave')}, 'subdividir'),
  faca: () => { const ax = $('#facaEixo').value; const n = {x: [1, 0, 0], y: [0, 1, 0], z: [0, 0, 1]}[ax]; const c = E.malha ? centroSel(E.modo === 'edicao' && selecionadosV().size ? selecionadosV() : new Set([...Array(E.malha.nv).keys()])) : new THREE.Vector3();
    const pos = $('#facaPos').value === '' ? c : new THREE.Vector3(...[0, 0, 0].map((_, k) => k === 'xyz'.indexOf(ax) ? +$('#facaPos').value : c.getComponent(k)));
    return fazer({op: 'cortar_plano', ponto: [pos.x, pos.y, pos.z], normal: n, modo: $('#facaModo').value}, 'cortar com plano'); },
  espelhar: () => fazer({op: 'espelhar', eixo: $('#espEixo').value}, 'espelhar'),
  girar: () => fazer({op: 'spin', ...selDict(), eixo: {x: [1, 0, 0], y: [0, 1, 0], z: [0, 0, 1]}[$('#spinEixo').value], angulo: P('#spinAng'), passos: P('#spinPas'), duplicar: $('#spinDup').checked}, 'girar (spin)'),
  ponte: () => fazer({op: 'ponte', ...selDict()}, 'ponte entre laços'),
  preencher: () => fazer({op: 'preencher', ...selDict()}, 'preencher'),
  mesclar: () => fazer({op: 'mesclar', ...selDict(), modo: $('#mescModo').value, distancia: 0.1}, 'mesclar'),
  apagar: () => fazer({op: 'apagar', ...selDict(), modo: 'apagar'}, 'apagar'),
  dissolver: () => fazer({op: 'apagar', ...selDict(), modo: 'dissolver'}, 'dissolver'),
  suavizar: () => fazer({op: 'suavizar', ...selDict(), voltas: P('#suaVoltas'), fator: 0.5}, 'suavizar'),
  duplicar: async () => { await fazer({op: 'duplicar', ...selDict(), mover: [10, 0, 0]}, 'duplicar'); },
  separar: () => fazer({op: 'separar', ...selDict(), modo: $('#sepModo').value}, 'separar'),
  juntar: () => fazer({op: 'juntar', pecas: E.pecas.map(p => p.nome).filter(n => n !== E.ativo && !E.ocultas.has(n))}, 'juntar peças visíveis na ativa'),
  normais: () => fazer({op: 'normais', ...selDict(), inverter: $('#normInv').checked}, 'normais'),
  triangular: () => fazer({op: 'triangular'}, 'triangular'),
};
document.querySelectorAll('[data-fe]').forEach(b => b.onclick = () => { if (b.dataset.fe !== 'juntar' && b.dataset.fe !== 'triangular' && b.dataset.fe !== 'espelhar' && E.modo !== 'edicao' && ['extrudar', 'inset', 'chanfro', 'loop', 'ponte', 'preencher', 'mesclar', 'apagar', 'dissolver'].includes(b.dataset.fe)) { info('Essa ferramenta é do modo Edição (Tab).', true); return; } FERR[b.dataset.fe]().catch(() => {}); });

// ------------------------------------------------------------------ modificadores
const MODS = {
  subdivisao: [['niveis', 'Níveis', 2]], espessura: [['espessura', 'Espessura (mm)', 2]], matriz: [['copias', 'Cópias', 3], ['dx', 'Deslocamento X (mm)', 30], ['dy', 'Y', 0], ['dz', 'Z', 0]],
  espelho: [['eixo', 'Eixo (x/y/z)', 'x']], chanfro: [['largura', 'Largura (mm)', 2], ['segmentos', 'Segmentos', 3]], booleano: [['operacao', 'cortar / juntar / intersecao', 'cortar']],
  remesh: [['voxel_mm', 'Voxel (mm)', 1]], reduzir: [['fracao', 'Fração que fica (0–1)', 0.5]],
  deformar: [['modo', 'dobrar / torcer / afunilar / esticar', 'dobrar'], ['angulo', 'Ângulo (°)', 45], ['fator', 'Fator', 0.5], ['eixo', 'Eixo (x/y/z)', 'y']],
  seguir_tracado: [['eixo', 'Eixo da peça que segue o traçado (x/y/z/-x)', 'x']], parafuso: [['angulo', 'Ângulo (°)', 360], ['passo', 'Subida por volta (mm)', 0], ['passos', 'Passos', 32], ['eixo', 'Eixo', 'y']],
  suavizar: [['voltas', 'Voltas', 5], ['fator', 'Fator', 0.5]], suavizar_corretivo: [['voltas', 'Voltas', 5]], esferizar: [['fator', 'Fator', 0.5]], onda: [['altura', 'Altura (mm)', 2], ['largura', 'Largura (mm)', 10]],
  triangular: [], soldar: [['distancia', 'Distância (mm)', 0.1]], deslocar: [['forca', 'Força (mm)', 2]], casca_wire: [['espessura', 'Espessura (mm)', 1]], aparar_borda: [],
};
function formMod() { const t = $('#modTipo').value; $('#modParams').innerHTML = MODS[t].map(([k, r, v]) => `<label>${r}</label><input data-k="${k}" value="${v}">`).join('') + (t === 'booleano' ? '<label>Com a peça</label>' : ''); $('#modCom').style.display = t === 'booleano' ? '' : 'none';
  $('#dicaTrac').style.display = t === 'seguir_tracado' ? '' : 'none'; }
$('#modTipo').innerHTML = Object.keys(MODS).map(k => `<option value="${k}">${k.replace(/_/g, ' ')}</option>`).join(''); $('#modTipo').onchange = formMod; formMod();
$('#modAplicar').onclick = () => {
  const t = $('#modTipo').value, p = {}; $('#modParams').querySelectorAll('input').forEach(i => { const v = i.value.trim(); p[i.dataset.k] = isNaN(+v) || v === '' ? v : +v; });
  if (t === 'matriz') { p.deslocamento = [p.dx, p.dy, p.dz]; }
  if (t === 'booleano') p.com = $('#modCom').value;
  if (t === 'seguir_tracado') { p.pontos = E.tracado.map(v => [v.x, v.y, v.z]); }
  fazer({op: 'modificador', tipo: t, params: p}, 'modificador ' + t.replace(/_/g, ' ')).catch(() => {});
};

// ------------------------------------------------------------------ traçado (curva que a peça segue)
const planoTrac = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
function addPontoTracado(e) {
  noMouse(e); ray.setFromCamera(mouse, cam); const c = E.malha ? centroSel(new Set([...Array(E.malha.nv).keys()])) : new THREE.Vector3();
  planoTrac.constant = -c.y; const p = new THREE.Vector3(); if (!ray.ray.intersectPlane(planoTrac, p)) return; E.tracado.push(p); desenharTracado();
}
function desenharTracado() { grupoTracado.clear(); if (!E.tracado.length) return; const g = new THREE.BufferGeometry().setFromPoints(E.tracado);
  grupoTracado.add(new THREE.Line(g, new THREE.LineBasicMaterial({color: 0x60d0ff}))); grupoTracado.add(new THREE.Points(g, new THREE.PointsMaterial({color: 0x60d0ff, size: 8, sizeAttenuation: false}))); }
$('#tracBt').onclick = () => { E.desenhando = !E.desenhando; $('#tracBt').classList.toggle('on', E.desenhando); ctl.enabled = !E.desenhando; info(E.desenhando ? 'Clique no chão (na altura da peça) para pôr os pontos do traçado. Clique de novo no botão para parar.' : `Traçado com ${E.tracado.length} pontos. Use o modificador “seguir traçado”.`); };
$('#tracLimpa').onclick = () => { E.tracado = []; desenharTracado(); };

// ------------------------------------------------------------------ impressora
$('#enviarImp').onclick = async () => {
  info('gravando o arquivo para a impressora...');
  try { const r = await api('/api/enviar_impressora', {formato: $('#fmtImp').value, nome: E.ativo || 'modelo', pecas: E.pecas.map(p => p.nome).filter(n => !E.ocultas.has(n))});
    const c = r.conferencia || {}; info(`Arquivo pronto: ${r.arquivo}\nConferência da peça ativa: ${c.imprime ? 'fechada, imprime' : `ATENÇÃO: ${c.buracos} bordas de buraco, ${c.arestas_nao_manifold} arestas soltas`}. Agora a aba “Preparar e imprimir”.`, !c.imprime);
  } catch (e) { info(e.message, true); }
};
$('#conferirImp').onclick = () => fazer({op: 'impressao'}, 'conferir impressão', true).then(r => { const c = r; info(`Peça ${E.ativo}: ${c.imprime ? 'fechada (imprime)' : 'NÃO imprime ainda'} · bordas de buraco ${c.buracos} · arestas soltas ${c.arestas_nao_manifold} · volume ${(c.volume_mm3 / 1000).toFixed(1)} cm³`, !c.imprime); }).catch(() => {});

// ------------------------------------------------------------------ teclado (só quando a aba está aberta)
addEventListener('keydown', e => {
  if (!document.querySelector('#tela-modelar').classList.contains('on') || /INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) return;
  const k = e.key.toLowerCase();
  if (E.transf) {
    if ('xyz'.includes(k) && k.length === 1) { E.transf.eixo = E.transf.eixo === k ? null : k; aplicarTransf(); }
    else if (/[0-9.\-]/.test(e.key)) { E.transf.num += e.key; E.transf.valor = parseFloat(E.transf.num) || 0; aplicarTransf(); }
    else if (k === 'backspace') { E.transf.num = E.transf.num.slice(0, -1); }
    else if (k === 'enter') confirmarTransf(); else if (k === 'escape') cancelarTransf();
    e.preventDefault(); return;
  }
  if (k === 'tab') { setModo(E.modo === 'edicao' ? 'objeto' : 'edicao'); e.preventDefault(); return; }
  if (e.ctrlKey && k === 'z') { (e.shiftKey ? FERRX.refazer : FERRX.desfazer)(); e.preventDefault(); return; }
  if (e.ctrlKey && k === 'b') { FERR.chanfro(); e.preventDefault(); return; }
  if (e.ctrlKey && k === 'r') { FERR.loop(); e.preventDefault(); return; }
  if (e.ctrlKey && k === 'j') { FERR.juntar(); e.preventDefault(); return; }
  if (e.shiftKey && k === 'd') { FERR.duplicar(); return; }
  if (e.ctrlKey) return;
  if (E.modo === 'edicao' && '123'.includes(k)) setSelModo({1: 'v', 2: 'e', 3: 'f'}[k]);
  else if (k === 'g' || k === 'r' || k === 's') iniciarTransf(k);
  else if (k === 'a') selecionarTudo();
  else if (k === 'b') iniciarCaixa();
  else if (k === 'o') $('#propBt').click();
  else if (k === 'e') FERR.extrudar().catch(() => {});
  else if (k === 'i') FERR.inset();
  else if (k === 'f') FERR.preencher();
  else if (k === 'm') FERR.mesclar();
  else if (k === 'x' || k === 'delete') FERR.apagar();
  else if (k === 'p') FERR.separar();
});
const FERRX = {desfazer: () => fazer({op: 'desfazer'}, 'desfazer'), refazer: () => fazer({op: 'refazer'}, 'refazer')};
ren.domElement.addEventListener('wheel', e => { if (E.transf && E.prop) { E.raio = Math.max(1, E.raio * (e.deltaY > 0 ? 1.1 : 0.9)); recalcPesos(); aplicarTransf(); $('#raioProp').textContent = E.raio.toFixed(1) + ' mm'; e.preventDefault(); e.stopPropagation(); } }, {capture: true, passive: false});

// Enquadrar (como o Home do Blender): a câmera mostra todas as peças visíveis
function enquadrar() {
  const caixa = new THREE.Box3(); [grupoAtivo, grupoOutras].forEach(g => g.children.forEach(o => o.isMesh && caixa.expandByObject(o)));
  if (caixa.isEmpty()) return;
  const c = caixa.getCenter(new THREE.Vector3()), r = Math.max(10, caixa.getSize(new THREE.Vector3()).length() / 2);
  const dist = r / Math.sin(cam.fov * Math.PI / 360) * 1.05, dir = cam.position.clone().sub(ctl.target).normalize();
  ctl.target.copy(c); cam.position.copy(c.clone().add(dir.multiplyScalar(dist))); ctl.update();
}
addEventListener('keydown', e => { if (e.key === 'Home' && document.querySelector('#tela-modelar').classList.contains('on')) { enquadrar(); e.preventDefault(); } });

// ------------------------------------------------------------------ começo
let jaEnquadrou = false;
export async function abrirModelar() {
  tamanho();
  if (!E.pecas.length) { try { await fazer({op: 'todas'}, 'ligar o Blender'); if (!E.pecas.length) await fazer({op: 'novo', forma: 'cubo', tamanho: 40}, 'cubo inicial'); } catch (e) { info('Não consegui ligar o Blender: ' + e.message, true); } }
  if (!jaEnquadrou) { jaEnquadrou = true; enquadrar(); }
}
window.SCAN3D_MODELAR = {abrir: abrirModelar, estado: E};

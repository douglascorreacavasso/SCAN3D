// SCAN3D — janela tipo Paint 3D (Claude, 17-18/11/2026). Visor 3D (three.js) + 4 abas.
import * as THREE from 'three';
import {OrbitControls} from '/vendor/three/addons/controls/OrbitControls.js';

const $ = s => document.querySelector(s);
const api = async (rota, corpo) => {
  const r = await fetch(rota, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(corpo)});
  const j = await r.json(); if (j.erro) throw new Error(j.erro); return j;
};

// ------------------------------------------------------------ visor
const el = $('#v');
const ren = new THREE.WebGLRenderer({antialias: true}); ren.setPixelRatio(Math.min(2, devicePixelRatio)); el.appendChild(ren.domElement);
const cena = new THREE.Scene(); cena.background = new THREE.Color(0x2b2d31);
const cam = new THREE.PerspectiveCamera(32, 1, 1, 20000); const ctl = new OrbitControls(cam, ren.domElement); ctl.enableDamping = true;
cena.add(new THREE.HemisphereLight(0xffffff, 0x8a8070, 1.15)); const sol = new THREE.DirectionalLight(0xffffff, 1.1); sol.position.set(1, 2, 1.5); cena.add(sol);
const chao = new THREE.GridHelper(400, 20, 0x5a5d64, 0x3c3e44); cena.add(chao);
let mc = null, me = null, fio = null, modo = 'cor', girar = false, centro = new THREE.Vector3(), tam = 200;
function b64(s, T) { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return new T(u.buffer); }
function geo(d) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(b64(d.posicoes, Float32Array), 3));
  g.setIndex(new THREE.BufferAttribute(b64(d.indices, Uint32Array), 1));
  if (d.cores) g.setAttribute('color', new THREE.BufferAttribute(b64(d.cores, Uint8Array), 3, true));
  g.computeVertexNormals(); return g;
}
function mostrar(dc, de) {
  [mc, me, fio].forEach(m => m && cena.remove(m));
  mc = new THREE.Mesh(geo(dc), new THREE.MeshStandardMaterial({vertexColors: !!dc.cores, color: dc.cores ? 0xffffff : 0xcfcfd4, roughness: .6}));
  me = de ? new THREE.Mesh(geo(de), new THREE.MeshStandardMaterial({vertexColors: true, roughness: .7})) : null;
  fio = new THREE.Mesh(mc.geometry, new THREE.MeshBasicMaterial({color: 0x55607a, wireframe: true}));
  const cx = new THREE.Box3().setFromObject(mc); centro = cx.getCenter(new THREE.Vector3()); tam = cx.getSize(new THREE.Vector3()).length() || 100;
  chao.position.y = cx.min.y; chao.scale.setScalar(tam / 200);
  ctl.target.copy(centro); usarModo(modo); vista(35);
}
function usarModo(m) {
  modo = m; [mc, me, fio].forEach(x => x && cena.remove(x));
  const alvo = m === 'ev' && me ? me : m === 'fio' ? fio : mc; if (alvo) cena.add(alvo);
  document.querySelectorAll('[data-m]').forEach(b => b.classList.toggle('on', b.dataset.m === m));
}
function vista(y) {
  const d = tam * 2.1;
  if (y === 'top') cam.position.set(centro.x, centro.y + d, centro.z + .001);
  else { const a = y * Math.PI / 180; cam.position.set(centro.x + d * Math.sin(a) * Math.cos(.2), centro.y + d * Math.sin(.2), centro.z + d * Math.cos(a) * Math.cos(.2)); }
  ctl.update();
}
document.querySelectorAll('[data-m]').forEach(b => b.onclick = () => usarModo(b.dataset.m));
document.querySelectorAll('[data-y]').forEach(b => b.onclick = () => vista(b.dataset.y === 'top' ? 'top' : +b.dataset.y));
$('#gira').onclick = e => { girar = !girar; e.target.classList.toggle('on', girar); };
function tamTela() { const w = el.clientWidth, h = el.clientHeight; ren.setSize(w, h); cam.aspect = w / h; cam.updateProjectionMatrix(); }
addEventListener('resize', tamTela); tamTela();
ren.setAnimationLoop(() => { if (girar && mc) { mc.rotation.y += .01; fio.rotation.y = mc.rotation.y; if (me) me.rotation.y = mc.rotation.y; } ctl.update(); ren.render(cena, cam); });
function info(html) { $('#info').innerHTML = html; }
function links(a) { return Object.entries(a || {}).map(([k, v]) => `<a href="${v}" download>${k.toUpperCase()}</a>`).join(' · '); }

// ------------------------------------------------------------ abas
document.querySelectorAll('.aba').forEach(b => b.onclick = () => {
  document.querySelectorAll('.aba').forEach(x => x.classList.toggle('on', x === b));
  const tela = {blender: 'tela-modelar', preparar: 'tela-preparar', puxar: 'tela-puxar'}[b.dataset.p];
  document.querySelectorAll('.tela').forEach(t => t.classList.toggle('on', t.id === tela));
  document.querySelector('#corpo').style.display = tela ? 'none' : '';
  document.querySelectorAll('.pn').forEach(p => p.classList.toggle('on', p.id === 'p-' + b.dataset.p));
  if (b.dataset.p === 'blender' && window.SCAN3D_MODELAR) window.SCAN3D_MODELAR.abrir();
  if (b.dataset.p === 'preparar' && window.SCAN3D_PREPARAR) window.SCAN3D_PREPARAR.abrir();
  if (b.dataset.p === 'puxar' && window.SCAN3D_PUXAR) window.SCAN3D_PUXAR.abrir();
  if (window.SCAN3D_TOUR) window.SCAN3D_TOUR.aoMudarAba(b.dataset.p);
  if (!tela) setTimeout(tamTela, 30);
});

// ------------------------------------------------------------ Modelar
const PADRAO = {
  caixa: {tamanho: [60, 40, 40], raio_canto: 4}, esfera: {raio: 25}, cilindro: {raio: 15, altura: 40},
  capsula: {a: [-20, 0, 0], b: [20, 0, 0], raio: 8}, toro: {raio_maior: 25, raio_menor: 5}, cone: {raio_base: 18, raio_topo: 4, altura: 36},
};
const CORES = ['#cfd6de', '#2b2d33', '#e9a04a', '#6fd0bb', '#d9d4c7', '#7d8fb3'];
let pecas = [];
function addPeca(p) { pecas.push(Object.assign({op: 'juntar', centro: [0, 0, 0], rot: [0, 0, 0], cor: CORES[pecas.length % CORES.length]}, p)); desenharPecas(); }
document.querySelectorAll('[data-f]').forEach(b => b.onclick = () => addPeca(Object.assign({forma: b.dataset.f}, JSON.parse(JSON.stringify(PADRAO[b.dataset.f])))));
function campoNum(i, chave, k, v) { return `<input type="number" step="1" value="${v}" data-i="${i}" data-c="${chave}" data-k="${k}">`; }
function desenharPecas() {
  $('#pecas').innerHTML = pecas.map((p, i) => {
    const vet = (chave, rot) => `<label>${rot}</label><div class="lin">${p[chave].map((v, k) => campoNum(i, chave, k, v)).join('')}</div>`;
    let campos = '';
    for (const [k, v] of Object.entries(p)) {
      if (['forma', 'op', 'cor', 'centro', 'rot', 'desenho', 'plano'].includes(k)) continue;
      campos += Array.isArray(v) ? vet(k, k.replace('_', ' ')) : `<label>${k.replace('_', ' ')}</label>${campoNum(i, k, -1, v)}`;
    }
    return `<div class="peca"><span class="x" data-del="${i}">✕ tirar</span><b>${i + 1}. ${p.forma}</b>
      <div class="lin"><div><label>Operação</label><select data-i="${i}" data-c="op">${['juntar', 'cortar', 'juntar_suave', 'intersecao'].map(o => `<option ${o === p.op ? 'selected' : ''}>${o}</option>`).join('')}</select></div>
      <div><label>Cor</label><input type="color" value="${p.cor}" data-i="${i}" data-c="cor" style="width:100%;height:32px"></div><div></div></div>
      ${vet('centro', 'Centro x, y, z')}${vet('rot', 'Giro x, y, z (°)')}${campos}</div>`;
  }).join('');
  $('#pecas').querySelectorAll('[data-i]').forEach(inp => inp.onchange = () => {
    const p = pecas[+inp.dataset.i], c = inp.dataset.c, k = +inp.dataset.k;
    const v = inp.type === 'number' ? parseFloat(inp.value) || 0 : inp.value;
    if (inp.dataset.k !== undefined && k >= 0) p[c][k] = v; else p[c] = v;
  });
  $('#pecas').querySelectorAll('[data-del]').forEach(x => x.onclick = () => { pecas.splice(+x.dataset.del, 1); desenharPecas(); });
}
// desenho livre (contorno fechado preenchido)
const cd = $('#des'), cx = cd.getContext('2d'); let pts = [], desenhando = false;
function limpaDes() { cx.fillStyle = '#fff'; cx.fillRect(0, 0, cd.width, cd.height); }
limpaDes();
const posC = (c, e) => { const r = c.getBoundingClientRect(); return [(e.clientX - r.left) * c.width / r.width, (e.clientY - r.top) * c.height / r.height]; };
cd.onpointerdown = e => { desenhando = true; pts = [posC(cd, e)]; };
cd.onpointermove = e => { if (!desenhando) return; pts.push(posC(cd, e)); cx.strokeStyle = '#333'; cx.lineWidth = 2; cx.beginPath(); const a = pts[pts.length - 2], b = pts[pts.length - 1]; cx.moveTo(a[0], a[1]); cx.lineTo(b[0], b[1]); cx.stroke(); };
cd.onpointerup = () => { desenhando = false; if (pts.length > 4) { cx.fillStyle = '#000'; cx.beginPath(); cx.moveTo(pts[0][0], pts[0][1]); pts.forEach(p => cx.lineTo(p[0], p[1])); cx.closePath(); cx.fill(); } };
$('#desLimpa').onclick = limpaDes;
$('#desInf').onclick = () => addPeca({forma: 'inflar', desenho: cd.toDataURL('image/png'), largura: 90, profundidade: 40, perfil: 0.5});
$('#desExt').onclick = () => addPeca({forma: 'extrudar', desenho: cd.toDataURL('image/png'), largura: 90, profundidade: 10, plano: 'frente'});
function receita() {
  const passos = pecas.map(p => JSON.parse(JSON.stringify(p)));
  if (+$('#esp').value) passos.push({espelhar: 'x'});
  if (+$('#oco').value > 0) passos.push({oco: +$('#oco').value});
  return {nome: 'modelo', passos, res: +$('#resM').value};
}
$('#gerarM').onclick = async () => {
  if (!pecas.length) { $('#msgM').textContent = 'Põe pelo menos uma forma.'; return; }
  $('#msgM').textContent = 'Gerando...'; $('#msgM').classList.remove('erro');
  try {
    const t = performance.now(); const j = await api('/api/modelar', receita());
    mostrar(j.modelo, null); const r = j.resumo;
    $('#msgM').textContent = `Pronto em ${((performance.now() - t) / 1000).toFixed(1)} s.`;
    info(`<b>Modelo</b>: ${r.tamanho_mm.join(' × ')} mm · volume ${(r.volume_mm3 / 1000).toFixed(1)} cm³ · ${r.triangulos} triângulos · ${r.fechada ? 'fechado (imprime)' : '<span style="color:#c06060">ABERTO</span>'}<br>Baixar: ${links(j.arquivos)}`);
  } catch (e) { $('#msgM').textContent = e.message; $('#msgM').classList.add('erro'); }
};
$('#salvarR').onclick = () => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(receita(), null, 1)], {type: 'application/json'})); a.download = 'receita_scan3d.json'; a.click(); };

// ------------------------------------------------------------ Foto -> 3D
const cvF = $('#cvF'), gF = cvF.getContext('2d'); let imgF = null, escF = 1, caixaF = null, pontoF = null, ini = null;
const lerArq = f => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = no; r.readAsDataURL(f); });
function pintaF() {
  if (!imgF) return; gF.drawImage(imgF, 0, 0, cvF.width, cvF.height);
  if (caixaF) { gF.strokeStyle = '#6f8fb8'; gF.lineWidth = 2; gF.strokeRect(caixaF[0] * escF, caixaF[1] * escF, caixaF[2] * escF, caixaF[3] * escF); }
  if (pontoF) { gF.fillStyle = '#e6aa3c'; gF.beginPath(); gF.arc(pontoF[0] * escF, pontoF[1] * escF, 5, 0, 7); gF.fill(); }
}
$('#arqF').onchange = async e => {
  const f = e.target.files[0]; if (!f) return; const url = await lerArq(f); imgF = new Image();
  imgF.onload = () => { escF = Math.min(380 / imgF.width, 380 / imgF.height); cvF.width = imgF.width * escF; cvF.height = imgF.height * escF; caixaF = pontoF = null; pintaF(); };
  imgF.src = url; imgF.dataset.url = url;
};
cvF.onpointerdown = e => { ini = posC(cvF, e); };
cvF.onpointerup = e => {
  if (!ini || !imgF) return; const fim = posC(cvF, e);
  if (Math.hypot(fim[0] - ini[0], fim[1] - ini[1]) < 6) pontoF = [fim[0] / escF, fim[1] / escF];
  else caixaF = [Math.min(ini[0], fim[0]) / escF, Math.min(ini[1], fim[1]) / escF, Math.abs(fim[0] - ini[0]) / escF, Math.abs(fim[1] - ini[1]) / escF];
  ini = null; pintaF();
};
$('#gerarF').onclick = async () => {
  if (!imgF) { $('#msgF').textContent = 'Escolha uma foto.'; return; }
  $('#msgF').textContent = 'Recortando e montando o 3D...'; $('#msgF').classList.remove('erro');
  try {
    const extras = [];
    const f2 = $('#arqF2').files[0]; if (f2) extras.push({imagem: await lerArq(f2), yaw: +$('#yawF2').value, pitch: +$('#pitF2').value, aproximado: true});
    const j = await api('/api/foto', {imagem: imgF.dataset.url, caixa: caixaF, ponto: pontoF, yaw: +$('#yawF').value, pitch: +$('#pitF').value,
      altura_mm: +$('#altF').value, res: +$('#resF').value, extras});
    mostrar(j.modelo, j.evidencia); window.SCAN3D_ULTIMO = j.arquivos; $('#recF').src = j.recorte; $('#recF').hidden = false;
    const r = j.relatorio, ev = r.evidencia || {}, md = r.medidas || {};
    $('#msgF').textContent = `Pronto em ${r.segundos} s. Recorte: confiança ${j.confianca_recorte}.`;
    info(`<b>Foto → 3D</b> · ${md.largura_mm} ± ${md.largura_incerteza_mm} mm de largura, ${md.profundidade_mm} ± ${md.profundidade_incerteza_mm} mm de profundidade (altura = ${md.altura_referencia_mm} mm informada)<br>
      Superfície: <span style="color:#46aa5a">${ev.observado_pct}% observada</span>, <span style="color:#c08a2c">${ev.inferido_pct}% inferida pelo espelho</span>, <span style="color:#d25050">${ev.desconhecido_pct}% desconhecida</span>.
      ${(r.conferencia || []).map(c => `${c.vista}: ${c.iou_pct}%`).join(' · ')}<br>Baixar: ${links(j.arquivos)}`);
  } catch (e) { $('#msgF').textContent = e.message; $('#msgF').classList.add('erro'); }
};

// ------------------------------------------------------------ Foto -> 3D pela IA local (Motor 3D aberto, opção nova 20/11)
$('#gerarFIA').onclick = async () => {
  if (!imgF) { $('#msgF').textContent = 'Escolha uma foto.'; return; }
  $('#msgF').textContent = 'Motor 3D local trabalhando (1 a 4 minutos; a primeira vez carrega o modelo)...'; $('#msgF').classList.remove('erro');
  try {
    const j = await api('/api/foto_ia', {imagem: imgF.dataset.url, caixa: caixaF, ponto: pontoF, altura_mm: +$('#altF').value});
    mostrar(j.modelo, null); $('#recF').src = j.recorte; $('#recF').hidden = false;
    const im = j.impressao || {};
    $('#msgF').textContent = `Pronto (IA local). Recorte: confiança ${j.confianca_recorte}.`;
    info(`<b>Foto → 3D (IA local)</b> · ${(im.tamanho_mm || []).join(' × ')} mm · ${im.imprimivel ? 'pronto para imprimir (fechado, parede ≥ 1 mm)' : 'precisa de ajuste para imprimir: ' + (im.erros || []).join(', ')}<br>
      A parte de trás é inventada pelo modelo (não foi vista na foto). Baixar: ${links(j.arquivos)}`);
  } catch (e) { $('#msgF').textContent = e.message; $('#msgF').classList.add('erro'); }
};

// ------------------------------------------------------------ Vídeo -> 3D
$('#gerarV').onclick = async () => {
  $('#msgV').textContent = 'Começando...'; $('#msgV').classList.remove('erro');
  try {
    const cxv = $('#cxV').value.trim(); const caixa = cxv ? cxv.split(/[ ,;]+/).map(Number) : null;
    if (caixa && (caixa.length !== 4 || caixa.some(isNaN))) throw new Error('A caixa precisa de 4 números: x, y, largura, altura.');
    const {tarefa} = await api('/api/video', {caminho: $('#camV').value, altura_mm: +$('#altV').value, volta_graus: $('#volV').value.trim(), pitch: +$('#pitV').value,
      caixa, chaves: +$('#chV').value, passo: +$('#psV').value, res: +$('#resV').value});
    const espera = async () => {
      const t = await (await fetch('/api/tarefa?id=' + tarefa)).json();
      if (t.estado === 'rodando') { $('#msgV').textContent = `${t.fase === 'aguardando' ? 'Na fila' : 'Rodando'} (${t.segundos} s)...\n` + (t.passos || []).slice(-6).join('\n'); setTimeout(espera, 1500); return; }
      if (t.estado === 'erro') { $('#msgV').textContent = t.erro; $('#msgV').classList.add('erro'); return; }
      mostrar(t.modelo, t.evidencia); window.SCAN3D_ULTIMO = t.arquivos; const r = t.relatorio, ev = r.evidencia || {}, md = r.medidas || {};
      $('#msgV').textContent = `Pronto em ${t.segundos} s. ${r.angulos}`;
      info(`<b>Vídeo → 3D</b> · fidelidade nos quadros-chave ${r.fidelidade_media_pct}% · ${md.largura_mm} × ${md.altura_mm} × ${md.profundidade_mm} mm<br>
        Superfície: ${ev.observado_pct}% observada, ${ev.inferido_pct}% inferida, ${ev.desconhecido_pct}% desconhecida.<br>Baixar: ${links(t.arquivos)}`);
    };
    espera();
  } catch (e) { $('#msgV').textContent = e.message; $('#msgV').classList.add('erro'); }
};

// ------------------------------------------------------------ Linhas
$('#gerarL').onclick = async () => {
  const f = $('#arqL').files[0]; if (!f) { $('#msgL').textContent = 'Escolha uma imagem.'; return; }
  $('#msgL').textContent = 'Analisando...'; $('#msgL').classList.remove('erro');
  try {
    const j = await api('/api/linhas', {imagem: await lerArq(f)});
    $('#imgL').src = j.imagem; $('#imgL').hidden = false;
    $('#msgL').textContent = `${j.segmentos} retas · ${j.pontos_de_fuga.length} pontos de fuga (${j.pontos_de_fuga.map(p => p.segmentos + ' retas, ' + p.eixo).join('; ')})` +
      (j.camera ? `\nFoco da câmera ≈ ${j.camera.foco_px} px (campo de visão ${j.camera.campo_de_visao_graus}°)` : '\nSem 2 pontos de fuga firmes: foco não medido') +
      `\n${j.elipses.length} elipses (rodas, olhos, arcos)` + (j.eixo && j.eixo.x != null ? `\nEixo de espelho em x = ${j.eixo.x} px, inclinação ${j.eixo.inclinacao}°, simetria ${j.eixo.nota}` : '');
  } catch (e) { $('#msgL').textContent = e.message; $('#msgL').classList.add('erro'); }
};
// ------------------------------------------------------------ ESCANEAR (06/12): fotos + vídeos -> objeto 3D para imprimir
let sessaoE = null, ultimoE = null, nuvemObj = null;
function contarE() {
  const nf = $('#arqE').files.length, nc = $('#camE').value.split(/\n/).filter(x => x.trim()).length;
  $('#contE').textContent = (nf || nc) ? `${nf} foto(s) escolhida(s) e ${nc} caminho(s) do PC para mandar.` : (sessaoE ? 'Escolha mais fotos ou vídeos para acrescentar.' : 'Nada escolhido ainda.');
}
$('#arqE').onchange = contarE; $('#camE').oninput = contarE;
function mostrarNuvem(pts) {
  if (nuvemObj) { cena.remove(nuvemObj); nuvemObj = null; }
  if (!pts || !pts.length) return;
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pts.flat()), 3));
  nuvemObj = new THREE.Points(g, new THREE.PointsMaterial({color: 0xd2503c, size: Math.max(.6, tam / 300)})); cena.add(nuvemObj);
}
async function escanearE(acrescentar) {
  $('#msgE').textContent = 'Lendo as fotos...'; $('#msgE').classList.remove('erro');
  try {
    const fotos = [];
    for (const f of $('#arqE').files) fotos.push({imagem: await lerArq(f), nome: f.name});
    const caminhos = $('#camE').value.split(/\n/).map(x => x.trim()).filter(Boolean);
    const medidas = {altura_mm: $('#altE').value, largura_mm: $('#larE').value, profundidade_mm: $('#proE').value};
    if (!acrescentar) sessaoE = null;
    if (!fotos.length && !caminhos.length && !acrescentar) throw new Error('Escolha fotos ou cole o caminho de um vídeo/pasta.');
    const r = await api('/api/escanear', {sessao: sessaoE, fotos, caminhos, medidas, retificar: $('#retE').checked});
    sessaoE = r.sessao; $('#arqE').value = ''; $('#camE').value = ''; contarE();
    const espera = async () => {
      const t = await (await fetch('/api/tarefa?id=' + r.tarefa)).json();
      if (t.estado === 'rodando') { $('#msgE').textContent = `${t.fase === 'aguardando' ? 'Na fila:' : 'Escaneando'} ${r.fotos} foto(s) e ${r.videos} vídeo(s) (${t.segundos} s)...\n` + (t.passos || []).slice(-6).join('\n'); setTimeout(espera, 1500); return; }
      if (t.estado === 'erro') { $('#msgE').textContent = t.erro; $('#msgE').classList.add('erro'); $('#maisE').disabled = !sessaoE; return; }
      ultimoE = t; mostrar(t.modelo, t.evidencia); mostrarNuvem(null); $('#nuvemE').textContent = 'Mostrar pontos achados'; window.SCAN3D_ULTIMO = t.arquivos;
      ['#maisE', '#paraModelarE', '#paraPrepararE'].forEach(s => $(s).disabled = false); $('#nuvemE').disabled = !(t.nuvem && t.nuvem.length);
      const rel = t.relatorio || {}, tm = rel.tamanho_mm || (rel.medidas ? {largura: rel.medidas.largura_mm, altura: rel.medidas.altura_mm, profundidade: rel.medidas.profundidade_mm} : {});
      const cams = rel.cameras || {}, ev = rel.evidencia || {}, dif = rel.diferenca_das_medidas_pct || {};
      $('#msgE').textContent = `Pronto (rodada ${t.rodada}, ${t.segundos} s).`;
      info(`<b>Escanear</b> · ${t.metodo === 'fotogrametria' ? `${cams.fotos_com_camera} de ${cams.fotos} imagens encaixaram (câmera achada)` : 'objeto liso: usei o vídeo girando'} ·
        ${tm.largura} × ${tm.altura} × ${tm.profundidade} mm (L × A × P)${rel.passo_mm ? ` · detalhe ${rel.passo_mm} mm` : ''}<br>
        Escala: ${rel.escala || 'pela altura informada'}${Object.keys(dif).length > 1 ? ` (diferença entre as medidas: ${Object.entries(dif).map(([k, v]) => k.replace('_mm', '') + ' ' + v + '%').join(', ')})` : ''}<br>
        ${ev.observado_pct != null ? `Superfície vista pelas fotos: ${ev.observado_pct}% · não vista: ${ev.desconhecido_pct}%<br>` : ''}
        ${rel.planos_retificados && rel.planos_retificados.planos ? `Faces retas endireitadas: ${rel.planos_retificados.planos}<br>` : ''}
        Fechado para imprimir: ${rel.fechada === false ? 'não' : 'sim'} · ${t.n_fotos} foto(s), ${t.n_videos} vídeo(s) nesta sessão. Para melhorar: mande mais fotos de outros ângulos e aperte ➕.<br>Baixar: ${links(t.arquivos)}`);
    };
    espera();
  } catch (e) { $('#msgE').textContent = e.message; $('#msgE').classList.add('erro'); }
}
$('#gerarE').onclick = () => escanearE(false);
$('#maisE').onclick = () => escanearE(true);
$('#novoE').onclick = () => { sessaoE = null; ultimoE = null; mostrarNuvem(null); ['#maisE', '#paraModelarE', '#paraPrepararE', '#nuvemE'].forEach(s => $(s).disabled = true); $('#msgE').textContent = 'Pronto para outro objeto.'; contarE(); };
$('#nuvemE').onclick = e => { if (nuvemObj) { mostrarNuvem(null); e.target.textContent = 'Mostrar pontos achados'; } else if (ultimoE) { mostrarNuvem(ultimoE.nuvem); e.target.textContent = 'Esconder pontos'; } };
async function levarE(aba) {
  if (!ultimoE || !ultimoE.arquivos || !ultimoE.arquivos.stl) return;
  $('#msgE').textContent = 'Abrindo no Blender...';
  try { await api('/api/blender_importar', {de_saida: ultimoE.arquivos.stl, extensao: 'stl', nome: 'escaneado', camada: 'Escaneados'}); $(aba).click(); }
  catch (e) { $('#msgE').textContent = e.message; $('#msgE').classList.add('erro'); }
}
$('#paraModelarE').onclick = () => levarE('#abaBlender');
$('#paraPrepararE').onclick = () => levarE('#abaPreparar');

addPeca({forma: 'caixa', tamanho: [80, 60, 60], raio_canto: 12, centro: [0, 50, 0]});

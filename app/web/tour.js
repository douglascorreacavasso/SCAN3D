// SCAN3D — TOUR DE BALÕES (padrão do doug, 01/12/2026): cada aba tem um passo a passo com balões que apontam o controle
// certo ("primeiro faça isso, depois isso"). Abre sozinho na primeira vez que a aba é aberta e pelo botão "❓ Tour desta aba".
(function () {
  const PASSOS = {
    puxar: [
      ['#blocoPuxAbrir', '1. Traga o último objeto escaneado (ou abra um STL).'],
      ['#blocoPuxFerr', '2. Escolha a mãozinha: Puxar (para fora), Empurrar (para dentro), Alisar, Deixar reto (achata a parte tocada), Arrastar (leva um pedaço junto com o mouse) ou Inflar.'],
      ['#vpux', '3. Aperte o botão esquerdo em cima do objeto e passe a mão. O círculo laranja mostra onde vai mexer. Botão direito gira a vista; a rodinha aproxima.'],
      ['#blocoPuxTam', '4. Mão grande mexe muito de uma vez; mão pequena faz detalhe. Com o espelho ligado, o outro lado muda igual.'],
      ['#blocoPuxFim', '5. Errou? Desfazer. Gostou? “Pronto! Preparar e imprimir” leva direto para a impressora.'],
    ],
    escanear: [
      ['#blocoEntradas', '1. Comece aqui: escolha as fotos do objeto (várias de uma vez, de todos os lados) e/ou cole o caminho de um vídeo ou de uma pasta do PC. Fotos e vídeo podem ir juntos.'],
      ['#blocoMedidas', '2. Se souber, escreva a altura real (ou a largura/profundidade). Pode ser um chute: é o que dá o tamanho certo para imprimir. Sem medida ele supõe 100 mm de altura e avisa.'],
      ['#blocoRetif', '3. Deixe marcado para objetos com faces retas (caixas, tampas, telas): ele endireita as faces que saem onduladas.'],
      ['#gerarE', '4. Clique em Escanear. Ele acha de onde cada foto foi tirada, esculpe o objeto e mostra o 3D ao lado (verde = visto pelas fotos, vermelho = nenhuma foto viu).'],
      ['#maisE', '5. Quer mais detalhe? Escolha mais fotos ou vídeos e clique em “Acrescentar e escanear de novo”: ele junta com os de antes e refaz mais fino.'],
      ['#blocoEnviarE', '6. Pronto? Abra no Modelar para puxar ou consertar, ou vá direto para “Preparar e imprimir”. “Mostrar pontos achados” mostra os pontos 3D que as fotos encontraram.'],
    ],
    blender: [
      ['#blocoAdd', '1. Comece aqui: escolha uma forma (cubo, cilindro, anel...) e o tamanho em mm, e clique em +. Ou abra um arquivo (STL, OBJ, PLY, GLB) ou traga o último 3D escaneado.'],
      ['#barraMod', '2. Esta barra é igual à do Blender: “Objeto” mexe na peça inteira; “Edição” (tecla Tab) mexe na malha. Em Edição escolha o que selecionar: Vértice (1), Aresta (2) ou Face (3).'],
      ['#vm', '3. Na tela 3D: clique para selecionar (Shift soma), A seleciona tudo, B faz uma caixa. Para mover aperte G, girar R, escalar S; depois X, Y ou Z trava o eixo, um número dá a medida exata e Enter confirma (Esc cancela). O liga a edição proporcional (a roda do mouse muda o raio).'],
      ['#dExt', '4. As ferramentas do Blender ficam aqui. Extrudar (E) puxa as faces selecionadas e você arrasta na hora. Abaixo: Inset (I), Chanfro (Ctrl+B), Corte em laço (Ctrl+R), Subdividir, Faca, Espelhar e Girar (spin).'],
      ['#blocoFerr', '5. Mais ferramentas: Ponte entre laços, Preencher (F), Mesclar (M), Apagar (X), Dissolver, Suavizar, Duplicar (Shift+D), Separar (P) e Juntar (Ctrl+J).'],
      ['#blocoTrac', '6. Para a peça seguir uma curva: clique em “Desenhar traçado”, ponha os pontos no chão e depois aplique o modificador “seguir traçado”.'],
      ['#pecasLista', '7. Peças e camadas: clique para ativar, clique duas vezes para renomear, o olho esconde. Dê a cada peça uma camada (Casca, Tela, Pernas...).'],
      ['#blocoMod', '8. Modificadores do Blender: subdivisão, espessura, matriz, espelho, chanfro, booleano (cortar uma peça com outra), remesh, reduzir, dobrar/torcer/afunilar, seguir traçado, parafuso e outros. Escolha, ajuste e clique em Aplicar.'],
      ['#blocoImp', '9. No fim: “Conferir” diz se a peça está fechada para imprimir; “Enviar para a impressora” grava em 3MF (ou STL/OBJ) e você continua na aba “Preparar e imprimir”.'],
      ['#desf', '10. Errou? Desfazer (Ctrl+Z) e Refazer (Ctrl+Shift+Z) guardam os últimos 40 passos.'],
    ],
    preparar: [
      ['#blocoMesa', '1. Primeiro diga o tamanho da mesa da sua impressora (mm).'],
      ['#prepPecas', '2. Marque as peças que vão para a mesa (vêm do Modelar). “Recarregar do Modelar” pega as mudanças.'],
      ['#blocoCortar', '3. Se a peça é grande ou precisa de duas partes: corte numa altura ou separe os pedaços soltos. Abaixo você pode deitar a peça e mudar a escala.'],
      ['#blocoInfill', '4. Estrutura interna: densidade do preenchimento e o padrão (giroide, grade, linhas, triângulos, colmeia, concêntrico). Acima ficam altura da camada e paredes.'],
      ['#blocoSup', '5. Suportes automáticos para partes no ar (ângulo, densidade e folga), saia e aba para grudar na mesa.'],
      ['#fatiarBt', '6. Clique em Fatiar: sai o G-code na pasta PARA_IMPRESSORA, com filamento, peso e tempo estimado.'],
      ['#barraPrep', '7. Prévia: arraste a régua para ver camada por camada; os quadradinhos ligam e desligam paredes, preenchimento, suportes, saia e aba.'],
    ],
    modelar: [
      ['#p-modelar', 'Formas rápidas: o jeito “Paint 3D”. Junte formas, desenhe e infle, deixe oco e gere o 3D. Para mexer na malha como no Blender use a aba “Modelar (estilo Blender)”.'],
    ],
    foto: [
      ['#arqF', '1. Escolha a foto do objeto.'],
      ['#cvF', '2. Se o fundo for bagunçado, arraste uma caixa em volta do objeto ou clique nele.'],
      ['#gerarF', '3. Diga o ângulo, a inclinação e a altura real, e clique em “Fazer o 3D”. Depois ele pode ir para o Modelar (“Trazer o último escaneado”).'],
    ],
    video: [
      ['#camV', '1. Cole o caminho do vídeo do objeto girando (ou da pasta de quadros).'],
      ['#gerarV', '2. Diga a altura real e clique em Escanear. Funciona melhor com o objeto parado num prato que gira e a câmera parada.'],
    ],
    linhas: [
      ['#arqL', '1. Escolha uma imagem e clique em Analisar: aparecem as retas, os 3 eixos, os círculos e o eixo de espelho.'],
    ],
  };
  let bal = null, mira = null, passos = [], k = 0, abaAtual = 'escanear';
  function css() {
    if (document.getElementById('tourCss')) return;
    const s = document.createElement('style'); s.id = 'tourCss';
    s.textContent = `.tourMira{position:fixed;border:3px solid #e6a23c;border-radius:10px;box-shadow:0 0 0 9999px #0005;pointer-events:none;z-index:9998;transition:all .2s}
      .tourBal{position:fixed;max-width:340px;background:#fffdf7;color:#2f3036;border:1px solid #e0c89a;border-radius:12px;padding:12px 14px;font:15px/1.45 'Segoe UI',sans-serif;z-index:9999;box-shadow:0 6px 24px #0003}
      .tourBal .seta{position:absolute;width:14px;height:14px;background:#fffdf7;border-left:1px solid #e0c89a;border-top:1px solid #e0c89a;transform:rotate(45deg)}
      .tourBal .bts{display:flex;gap:6px;justify-content:flex-end;margin-top:10px}.tourBal button{padding:5px 10px;border:1px solid #dcd8d0;border-radius:8px;background:#faf9f6;cursor:pointer;font:inherit;font-size:14px}
      .tourBal button.pri{background:#e3ebf5;border-color:#6f8fb8}.tourBal small{color:#6c6d76}`;
    document.head.appendChild(s);
  }
  function fechar() { bal && bal.remove(); mira && mira.remove(); bal = mira = null; }
  function mostrar() {
    fechar(); if (k < 0 || k >= passos.length) return;
    const [sel, texto] = passos[k]; const alvo = document.querySelector(sel);
    if (!alvo || !alvo.getClientRects().length) { k++; return mostrar(); }
    const det = alvo.closest('details'); if (det) det.open = true;
    alvo.scrollIntoView({block: 'nearest'});
    const r = alvo.getBoundingClientRect();
    mira = document.createElement('div'); mira.className = 'tourMira'; Object.assign(mira.style, {left: r.left - 4 + 'px', top: r.top - 4 + 'px', width: r.width + 8 + 'px', height: r.height + 8 + 'px'}); document.body.appendChild(mira);
    bal = document.createElement('div'); bal.className = 'tourBal';
    bal.innerHTML = `<div class="seta"></div><div>${texto}</div><div class="bts"><small style="margin-right:auto">${k + 1} de ${passos.length}</small>` +
      `${k ? '<button data-a="v">Voltar</button>' : ''}<button data-a="f">Fechar</button><button class="pri" data-a="p">${k < passos.length - 1 ? 'Próximo' : 'Terminar'}</button></div>`;
    document.body.appendChild(bal);
    const b = bal.getBoundingClientRect(), W = innerWidth, H = innerHeight, seta = bal.querySelector('.seta');
    let x, y;
    if (r.right + b.width + 20 < W) { x = r.right + 14; y = Math.min(H - b.height - 8, Math.max(8, r.top)); Object.assign(seta.style, {left: '-8px', top: '18px', transform: 'rotate(-45deg)'}); }
    else if (r.left - b.width - 20 > 0) { x = r.left - b.width - 14; y = Math.min(H - b.height - 8, Math.max(8, r.top)); Object.assign(seta.style, {right: '-8px', top: '18px', transform: 'rotate(135deg)'}); }
    else if (r.bottom + b.height + 20 < H) { x = Math.min(W - b.width - 8, Math.max(8, r.left)); y = r.bottom + 14; Object.assign(seta.style, {left: '20px', top: '-8px'}); }
    else { x = Math.min(W - b.width - 8, Math.max(8, r.left)); y = Math.max(8, r.top - b.height - 14); Object.assign(seta.style, {left: '20px', bottom: '-8px', transform: 'rotate(225deg)'}); }
    Object.assign(bal.style, {left: x + 'px', top: y + 'px'});
    bal.querySelectorAll('button').forEach(bt => bt.onclick = () => { const a = bt.dataset.a; if (a === 'f') return fechar(); k += a === 'p' ? 1 : -1; if (k >= passos.length) return fechar(); mostrar(); });
  }
  function iniciar(aba) { css(); passos = PASSOS[aba] || []; k = 0; if (passos.length) mostrar(); }
  function jaViu(aba) { try { return localStorage.getItem('scan3d_tour_' + aba) === '1'; } catch (e) { return true; } }
  function marcar(aba) { try { localStorage.setItem('scan3d_tour_' + aba, '1'); } catch (e) { } }
  window.SCAN3D_TOUR = {
    aoMudarAba(aba) { abaAtual = aba; fechar(); if (!jaViu(aba)) { marcar(aba); setTimeout(() => iniciar(aba), 700); } },
    iniciar,
  };
  addEventListener('keydown', e => { if (e.key === 'Escape' && bal) fechar(); });
  addEventListener('resize', () => { if (bal) mostrar(); });
  document.addEventListener('DOMContentLoaded', () => { const b = document.getElementById('tourBt'); if (b) b.onclick = () => iniciar(abaAtual); if (!jaViu('escanear')) { marcar('escanear'); setTimeout(() => iniciar('escanear'), 900); } });
})();

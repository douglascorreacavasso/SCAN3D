# SCAN3D — documentação técnica e histórico consolidado

Autor: Douglas Corrêa Cavasso. | 2026-12-12

## Lote 08 — migração documental e limpeza da biblioteca (12/12/2026)

O diagnóstico técnico de 14 páginas foi incorporado integralmente em texto ao fim deste documento, incluindo as 13 áreas, critérios, métricas históricas, tabelas e roadmap. A diagramação Word não é parte do código. O plano é um registro histórico do estado no commit b5b959e; consultar os lotes posteriores para o andamento atual. A interface e ferramentas do pacote complementar ainda não estão totalmente publicadas. Não houve teste funcional nesta rodada de consolidação.

## Lote 07 — consolidação sem duplicação (12/12/2026)

Fonte única do núcleo: `scan3d/`. Comparados os hashes dos vinte pares de arquivos Python: dezenove idênticos; a fotogrametria do pacote é a revisão mais recente, com cache RootSIFT do lote 06. Removidas as cópias da raiz, os caches compilados e os backups .antes_* do snapshot ativo; recuperáveis pelo commit anterior 1209919a50d577b08858e85e99664811d2064a14, sem reescrever o histórico. O módulo de qualidade e os testes permanecem em suas pastas. As referências de terceiros foram incorporadas a este documento, que passa a ser a documentação técnica e histórico único. README é apenas a entrada do projeto; não é um segundo histórico. Relatórios por lote não devem ser criados daqui em diante.

Arquivos originais da interface e ferramentas ainda estão no ZIP complementar; o Git não é um pacote completo. Nenhum motor foi alterado nesta limpeza. Não houve homologação de execução integral. Não publicar dados do usuário, caches ou resultados gerados. Futuras alterações devem modificar a fonte canônica no lugar e acrescentar o histórico em ordem decrescente.

## Lote 06 — P0: checkpoints de características visuais (12/12/2026)

Novo cache local opcional de pontos e descritores RootSIFT em NPZ sem pickle. Identidade SHA-256 por pixels, máscara, parâmetros e versão do motor/OpenCV/NumPy. Resultados validados por formato, dimensões e finitude; gravação atômica; limite de admissão de 256 MiB em um executor (sem limpeza automática). A fotogrametria original chama a mesma função de extração apenas para imagens não encontradas no cache; continua recalculando correspondências, poses, reconstrução e segmentação. Contadores de reutilização no relatório de câmeras. Servidor do ZIP habilita DADOS/cache_sift. Chamadores antigos continuam sem cache por padrão.

Testes locais: 26 aprovados (5 novos, com OpenCV SIFT real em imagens sintéticas e verificação de igualdade exata dos descritores reaproveitados; 21 regressões, incluindo HTTP com motores simulados). O teste de extração reproduz a rotina RootSIFT original; não executa o pacote completo do GitHub. A integração do motor publicado e a qualidade geométrica em objetos reais não foram executadas. Sem benchmark representativo, sem validação de GPU, sem retomada de poses ou de reconstrução. Cache descartável, não equivale a backup de projeto. Servidor/interface continuam no ZIP complementar; nenhum arquivo histórico ou dado pessoal publicado.

## Lote 05 — P0: fila persistente (12/12/2026)

Novo módulo qualidade/fila.py com SQLite, até oito tarefas admitidas, um executor de vídeo/escaneamento por processo, registro de estado e das últimas 100 mensagens, resultado persistido e histórico de 50 tarefas. Interrupções detectadas na abertura do banco são marcadas como erro/interrompida, nunca como concluídas. Não há retomada do ponto algorítmico nem reinício automático. A integração local do servidor usa /api/tarefas, /api/tarefa, bloqueio de admissão antes de adicionar entradas, e nova página Tarefas com repetição explícita de sessões a partir das entradas salvas. Vídeos externos precisam continuar disponíveis.

21 testes locais passaram: cinco novos unitários de fila, um novo HTTP com motor simulado e 15 regressões anteriores (incluindo HTTP simulado). Testes de recuperação usam registro sintético de interrupção e reabertura real do banco; não simularam desligamento físico. Sintaxe Python e JS revisadas. Não foram testados motores reais, consumo de RAM/GPU, cancelamento, execução multiprocesso, retomada intermediária ou instaladores. Histórico SQLite ainda sem política de retenção. Publicação parcial: módulo, testes unitários, inicializador e documentação; servidor e interface integrados permanecem no ZIP local de sobreposição. Nenhum motor original alterado.

## Lote 04 — P0: proteção de sessões e servidor local (12/12/2026)

Detectados no servidor recuperado: escritas concorrentes no mesmo sessao.json, sobrescrita de rodadas e ausência de validação de Host/Origin. Implementados Reservas, gravar_json e pedido_local. A interface recuperada foi adaptada no ZIP local: reserva exclusiva por sessão até finalizar a tarefa, numeração persistida antes da execução, resposta HTTP 409 para sessão ocupada, verificação de Host, Origin e Content-Type. Inicializador verifica o novo módulo.

Resultado local: 14 testes unitários (5 novos + 9 regressões) aprovados, incluindo concorrência de 16 threads e preservação do JSON após falha de serialização. Seis verificações HTTP reais em loopback com motores substituídos por stubs: 200 ping legítimo, 403 Host externo, 403 texto simples, 403 origem externa, 200 JSON legítimo, 409 sessão ocupada. Não equivalem a teste real de reconstrução. A trava é por processo; não há recuperação automática de tarefa interrompida, fila persistente, auditoria completa de uploads ou homologação desktop.

Publicação: módulo, testes, verificação do inicializador e histórico; servidor integrado permanece no ZIP de sobreposição, ainda ausente do Git. O acesso direto do ambiente de arquivos a github.com falhou por DNS. Nenhum motor original modificado.

## Lote 03: SCAN3D.rar — 12/12/2026

746 entradas, 630 arquivos e 262.027.862 bytes descompactados: 584 em MATERIAL_BASE (583 arquivos de seis repositórios externos e um índice), 40 em PARA_IMPRESSORA (29 G-code, seis 3MF, cinco STL) e seis arquivos de documentação, inicializador e backups. MOTORES contém apenas diretórios vazios. Os três RAR não contêm o pacote próprio scan3d/.

Descoberta: o commit original 175b2e38d3479e7203fce29740cf5729183fdfe5 tinha os motores Python diretamente na raiz do Git. O commit e2187c0f153b92e5be3c48c32fecad3c7fe0eea5 copiou os 20 blobs originais para scan3d/ sem alterar seu conteúdo, mantendo a raiz original para compatibilidade e reversão. Os imports da interface recuperada apontam para esse pacote.

O inicializador de desenvolvimento foi adaptado para caminhos relativos, verificação dos 20 arquivos e cinco dependências, e confirmação da identidade do servidor local. Três novos testes unitários e seis de calibração passaram no pacote local; a execução real do servidor não foi testada, pois a interface e o núcleo estão em ambientes separados. O novo ZIP local é uma sobreposição do repositório, não um instalador nem um pacote independente. Os manuais históricos foram preservados localmente; não publicar caminhos locais, vídeos, resultados de impressão e códigos de terceiros indiscriminadamente. Ver catálogo de referências.

O estado histórico de 07/12 documenta que escaneamento é a finalidade principal e que Impressora 3D se tornou um projeto independente. Preservar exportação e fatiador existente; não confundir projetos. Números antigos não constituem homologação atual.

## Lote 02: PROGRAMA2.rar — 12/12/2026

406 arquivos (593.419.050 bytes descompactados): 361 em DADOS, 39 em app, 6 em ferramentas. Recuperados o servidor, interface web local e biblioteca Three.js, dois laços de calibração, gabaritos Blender, galeria e aprendizagem por aval. Backups .antes_* e cache ficam nos RAR originais; dados históricos não publicados.

Publicados `qualidade/calibracao.py` e `testes/teste_calibracao_integrada.py`: verificação de todos os casos, rejeição de notas inválidas e regressão de cobertura, leitura de histórico sem certificação. Seis testes unitários passaram localmente. O ZIP de recuperação entregue na conversa contém os fontes originais reorganizados, adaptações no laço professor/aluno e servidor, página de calibração e testes do primeiro lote. O ZIP não foi transferido ao GitHub: conector aceita texto, e a rede do ambiente de arquivos não resolve github.com. Não confundir os arquivos publicados com o pacote completo.

21 scripts Python passaram análise sintática; 11 JS passaram node --check. Estado histórico: quatro ciclos, um aceito, um caso sem nota. Não houve execução real do scanner, Blender ou fatiamento. Ainda faltam os módulos de scan3d/, os motores externos, o inicializador e instaladores. A interface e o laço integrados não estão homologados.

## Lote 01: PROGRAMA.rar
Inventário: 526 entradas, 442 arquivos; 408 em SAIDA/ (753.387.702 bytes descompactados) e 34 em testes/ (4.763.954 bytes). Foram extraídos e analisados sintaticamente 12 scripts Python, todos aceitos por ast.parse. Não foram executados testes funcionais.

O lote contém testes de fotogrametria, contorno, textura, rastreio, reconstrução, fatiamento, impressão, servidor local e estresse; fichas JSON; resultados históricos e G-code comparativo. SAIDA contém 221 arquivos em _teste, 101 em app, 52 em galeria, 33 em reais e 1 em testes. Esses resultados não devem ser publicados automaticamente por volume e possível conteúdo pessoal.

Dependências internas referenciadas, ausentes no lote: scan3d.contorno, escanear, ficha, linhas, modelagem, rastreio, reconstrucao, render, gabaritos, fotogrametria e fatiador. Dependências externas detectadas: numpy, OpenCV, psutil, scipy e shapely. Teste da janela usa servidor local porta 8841.

## Integração
Preservar os testes em testes/ com seus caminhos relativos até recuperar o núcleo. Manter SAIDA como dados locais; preservar originais. Não tratar resultados anteriores como homologação atual. Não sobrescrever arquivos existentes sem comparação. O README e index ainda não foram recuperados (consulta anterior retornou 404); a raiz não pôde ser listada pelo conector.

## Status
- Inventário e sintaxe dos 12 scripts: APROVADO (escopo restrito).
- Execução funcional, compatibilidade, instaladores, interface, regressão: NÃO TESTADO.
- Núcleo executável: não localizado neste lote.
- Próximos lotes: procurar pasta scan3d/, ponto de entrada, interface, assets, configurações e empacotamento. Integrar somente após comparação com o conteúdo existente.

## Histórico recuperado anterior aos lotes — registros originais, não revalidados

- **07/12/2026:** tema escuro nas interfaces; registros de 59/59 ataques do fatiador, 20/20 da janela e 67/67 da bateria geral. Perfil TwoTrees BLU-3 V2 i3 direct drive e pontes com ancoragem. BMO texturizado 26,5% de superfície dentro da tolerância histórica; a Impressora 3D tornou-se projeto separado. Impressão física pendente.
- **06/12:** perfil de impressora e acabamento de paredes; correções de anéis vazados, cortes em vértices, espaçamento de linhas e preenchimento de paredes finas. Comparação histórica com PrusaSlicer 2.9.5. Escaneamento de 32 fotos de robô de referência registrado em 127 s, dimensões 108 × 56,8 × 38,3 mm.
- **02–06/12:** escaneamento como função principal, sessão acumulativa, fotogrametria própria, retificação e edição Puxar. Professor/aluno: BMO 22,3 → 26,5% dentro de 1,9 mm; teto de silhueta estimado em 43%; robô 81,3% contra teto 83%. COLMAP não instalado naquele registro; cavar raios ficou desativado após piora. Recorte direto em fundo liso para vídeo.
- **01/12:** edição de malhas com Blender 2.93 via servidor local; ferramentas de seleção e transformação, extrusão, inset, chanfro, corte, espelhamento, modificadores e desfazer. Preparação de impressão, G-code, 3MF, prévia de camadas e tour. Eilik de vídeo real: correspondência de silhuetas de 97% em duas fotos, não precisão volumétrica; 83% da superfície registrada como observada.
- **30/11:** primeiros ensaios com vídeos reais de EMO e BMO; falhas com objetos articulados e movimento da câmera, não aprovados. Referências em vídeo preservadas nos arquivos originais.
- **25/11:** refinamento do contorno em fundo texturizado (98,1 → 98,8% nas 20 fotos históricas); rastreamento sob textura, ruído e oclusão ainda limitado (19/40). Variações de campo contínuo, escala pela caixa e outras opções foram desativadas por regressão.
- **21–22/11:** reorganização de caminhos e levantamento do projeto.
- **17–18/11:** desenvolvimento inicial de visão, contornos, linhas, modelagem SDF, reconstrução de fotos, rastreamento, integração Blender, ficha de robôs e janela local.

Os manuais, contratos completos e registros legados permanecem preservados nos RAR de origem. A síntese acima evita repetir documentos ou expor caminhos particulares no Git público.

## Arquitetura e manual de desenvolvimento

- `scan3d/`: motores de visão, reconstrução, modelagem, exportação e fatiamento. Importar pelo pacote, nunca pelos antigos arquivos da raiz.
- `app/`: servidor e interface local (ainda no pacote complementar); `app/web/vendor/` abriga bibliotecas e licenças de terceiros.
- `qualidade/`: calibração, sessões, fila e checkpoints; `testes/`: validações; `ferramentas/`: utilitários operacionais recuperados (ainda no pacote complementar).
- `documentos/RECUPERACAO.md`: documento único, incluindo histórico, referências e estado de homologação. Atualizar este arquivo, sem criar LOTE*.md.
- Raiz: somente entrada, apresentação e configuração do repositório. Dados de execução, resultados, logs e cache ficam locais e fora do versionamento.

Para desenvolver, reunir os fontes da interface com o núcleo e executar `python iniciar_scan3d.py --check`. O BAT é um atalho de desenvolvimento, não instalador. A interface usa servidor local; a página de apresentação e a distribuição nativa ainda não estão homologadas. Prioridades: completar publicação da interface, testar inicialização integrada, checkpoints de correspondências/poses, recursos de CPU/GPU/RAM, seleção de captura, reconstrução densa e metrologia. As validações históricas não substituem testes atuais.


## Referências externas recuperadas — 12/12/2026

O RAR SCAN3D contém 583 arquivos em seis repositórios externos. Não são motores próprios do SCAN3D. Catálogo baseado nas fichas DE_ONDE_VEIO.txt e nas pastas originais; não houve execução ou auditoria integral.

| Origem | Licença declarada | Uso a investigar | Arquivos |
|---|---|---|---:|
| https://github.com/dfki-ric/phobos | BSD-3-Clause | robótica / URDF / SDF | 190 |
| https://github.com/SBCV/Blender-Addon-Photogrammetry-Importer | MIT | importação de fotogrametria | 176 |
| https://github.com/pageauc/speed-camera | Apache-2.0 | rastreio e vídeo | 114 |
| https://github.com/LeonLok/Multi-Camera-Live-Object-Tracking | GPL-3.0 | rastreio multicâmera | 70 |
| https://github.com/RizwanMunawar/yolov7-object-tracking | AGPL-3.0 | detecção e rastreio | 22 |
| https://github.com/srianant/kalman_filter_multi_object_tracking | MIT | filtro de Kalman e associação | 11 |

Os fontes de terceiros e suas licenças ficam preservados no RAR original. Não incorporar automaticamente nem executar scripts baixados; revisar segurança, compatibilidade e obrigações de licença antes de qualquer integração. Não redistribuir pesos de modelos ou vídeos sem verificar direitos.


## Diagnóstico técnico e plano de evolução — registro original (12/12/2026)

Transcrição textual do relatório de 14 páginas. As referências aos ZIP e relatórios por lote são históricas. O estado atual é registrado acima.

### Apresentação

```text
RELATÓRIO DE EVOLUÇÃO / VERSÃO 1.0



SCAN3D
Diagnóstico técnico e plano de evolução
Da recuperação dos componentes originais a uma plataforma local de escaneamento, reconstrução,
modelagem e preparação de objetos 3D.
Projeto idealizado e desenvolvido por Douglas Corrêa Cavasso. Análise técnica elaborada com apoio de
inteligência artificial. Data: 12 de dezembro de 2026.

Conclusão principal
O SCAN3D já possui uma base técnica relevante. O desafio imediato não é criar outro motor: é unir os
componentes recuperados, provar a execução integral e melhorar a fidelidade da reconstrução. A
arquitetura atual é particularmente limitada em concavidades, objetos lisos, superfícies reflexivas, oclusões
e movimentos não rígidos. O produto deve evidenciar o que foi medido e o que foi inferido, em vez de
confundir uma malha bonita com uma cópia fiel.

Estado desta análise
Dimensão                   Resultado
Código local               23 scripts Python e 11 JavaScript passaram verificação sintática.
Testes unitários           9/9 aprovados nesta revisão, nos módulos de calibração e diagnóstico.
Repositório                Núcleo original reorganizado no commit e2187c0; referência b5b959e. A interface
                           ainda não estava disponível no Git nessa referência.
Homologação                Execução integrada, câmera, GPU, Blender, impressão física e instaladores não
                           testados nesta análise.


Roteiro de leitura
01 Diagnóstico e escopo • 02 Arquitetura • 03 Captura • 04 Fotogrametria • 05 Geometria e metrologia •
06 Edição e impressão • 07 Rastreamento e robótica • 08 Aprendizagem • 09 Interface • 10 Segurança e
desempenho • 11 Distribuição • 12 Homologação • 13 Roadmap e referências.
```

### 01 Diagnóstico e escopo

```text
A prioridade funcional registrada em 02–06/12 é escanear fotos e vídeos para obter um objeto 3D editável,
mensurável e imprimível. O fatiador permanece como capacidade existente, mas a gestão de impressoras
tornou-se um projeto separado em 07/12.

Inventário funcional e limites
Área              Capacidade recuperada                             Próxima exigência
Visão             Contorno, linhas, eixos, rastreio e máscaras      Segmentação robusta e rastreio com confiança
Escaneamento      Sessões incrementais, fotos/vídeos, silhuetas     Reconstrução densa, escala confiável, revisão
                  e câmera estimada                                 de vistas
Modelagem         SDF, extrusão, inflar, operações booleanas,       Histórico editável, medidas, topologia e
                  Blender e pincéis                                 preservação de evidência
Saída             STL, OBJ, PLY, DXF, visor JSON; GLB em fluxos     Exportação consistente, unidades e metadados
                  específicos
Qualidade         Professor/aluno, críticos e aval                  Banca independente, métricas múltiplas e
                                                                    rollback
Integração        Fichas ROBOFICINA e contratos OTA/Ocrota;         Interfaces versionadas e adaptadores opcionais
                  CIS/GEP


O que os números históricos realmente mostram
O histórico registra 183/200 no estresse geral, 13/20 em vídeo e 19/40 no rastreamento difícil; não são
resultados executados agora. O BMO texturizado alcançou 26,5% da superfície dentro da tolerância
histórica de 1,9 mm, com teto estimado de 43% para silhueta; outro robô chegou a 81,3% contra teto de
83%. O vídeo do BMO liso registrou 16,5%. As métricas usam gabaritos e não são equivalentes a uma taxa
geral de sucesso em objetos reais.
A conclusão é investir em captura e reconstrução antes de ampliar menus. Não adotar “100%” como
promessa universal: uma única foto não informa profundidade, interior ou partes ocultas de forma unívoca.
Base de evidência: ESTADO.md, INTERFACE.md, LOTE03.md; código scan3d/ no commit b5b959e.
```

### 02 Arquitetura e recuperação

```text
A primeira entrega utilizável deve partir de um único checkout reproduzível, com os motores originais e a
interface recuperada no mesmo diretório de trabalho. Não substituir código funcional por
reimplementações simplificadas.

Estrutura proposta
Camada                         Responsabilidade e destino
scan3d/                        Motores originais: contorno, rastreio, SfM, reconstrução, SDF, retificação, fatiamento.
                               Manter imports e contratos.
app/                           Servidor local, aplicação Three.js, camada desktop e API versionada.
servicos/                      Orquestração de sessão, tarefas, ingestão, exportação, gestão de recursos e
                               adaptadores.
qualidade/ + ferramentas/      Calibração operacional, professor/aluno, críticos, gabaritos e feedback.
testes/                        Unitários, integração, regressão, adversariais e amostras pequenas licenciadas.
documentos/ + assets/          Manual, histórico único, licenças, ícones, capturas reais, tutoriais.
config/ + instaladores/        Configuração de ambiente, empacotamento e CI; dados do usuário fora do código
                               instalado.


Ações P0 — consolidação
•   Publicar os arquivos de app/ e ferramentas/ que estão no ZIP lote03, após conferir licenças e segredos;
    validar hashes, criar manifesto de migração e tag de recuperação. Confirmar que os 20 módulos estão
    presentes e importáveis.
•   Unificar as versões duplicadas da raiz e de scan3d/ somente após testes de importação e contratos.
    Manter tag/branch de reversão; não apagar backups ou dados originais.
•   Criar pyproject.toml, lock de dependências por plataforma, catálogo de capacidades e testes mínimos
    de arranque. Resolver Blender, CIS e GEP por configuração, sem obrigar que outros programas estejam
    instalados.
•   Criar esquema de projeto com UUID, unidades, câmera, fontes, versão do motor, hashes, parâmetros e
    resultados. Migrar DADOS/ e SAIDA/ sem perda; preservar formatos anteriores por leitores de
    compatibilidade.
Aceite: instalação de desenvolvimento limpa a partir de um commit, importação dos módulos, abertura da
interface e fluxo de um gabarito até exportação; sem caminhos específicos da máquina do autor.
Base de evidência: LOTE03.md; iniciar_scan3d.py; GitHub scan3d/__init__.py, aprendizado.py, contorno.py e blender.py.
```

### 03 Captura, fotos e vídeos

```text
A qualidade da entrada define o teto alcançável. A aplicação precisa atuar como orientador de captura e
não apenas como botão para executar a reconstrução.

Assistente de captura
•   Criar fluxos para foto única (aproximação), múltiplas fotos, mesa giratória, câmera em movimento,
    vídeo misto e importação de pastas. Explicar requisitos de cada modo, guiar distância, iluminação
    difusa, foco, sobreposição e cobertura de topo/base.
•   Antes de processar, classificar nitidez, exposição, recorte, tamanho do objeto, repetição, movimento e
    quantidade de pontos. Exibir miniaturas com motivo de rejeição e permitir seleção manual. Propor
    onde obter novas vistas em um mapa de cobertura.
•   Permitir recorte temporal, seleção de quadros, rotação EXIF, mascaramento com pincel,
    apagar/recuperar e comparar com o quadro original. Preservar fotos e vídeos brutos; usar cache
    derivado por hash.
•   Oferecer modo objeto liso/reflexivo: fundo uniforme, máscara assistida e recomendações de
    iluminação ou marcadores removíveis seguros para o objeto. Não exigir aplicação de pó ou produtos
    que possam danificar a superfície.

Melhoria da sessão incremental
Hoje a fotogrametria trabalha com teto de 80 fotos, lado de 1280 pixels e 24 quadros por vídeo (valores
padrão). A interface acrescenta fontes e reexecuta a sessão. Melhorar com seleção por qualidade e
diversidade angular, deduplicação perceptual, armazenamento da resolução original, cache de descritores e
reuso da solução de câmera quando novas vistas forem adicionadas.
Separar entradas recebidas, aceitas, processadas e rejeitadas. Mostrar o ganho de cobertura por rodada,
pois mais fotos podem piorar a solução quando estão borradas, repetidas ou representam um objeto que
mudou.

Critério de aceite
Com um vídeo longo e fotos repetidas, selecionar vistas representativas sem carregar o vídeo completo em
RAM; retomar o projeto após interrupção sem perder entradas. O usuário deve conseguir identificar por
que uma imagem foi descartada e substituí-la. Capturas reais e sintéticas devem ser avaliadas
separadamente.
Base de evidência: fotogrametria.py, linhas 40–142; app/servidor.py, escanear_fg; app/web/app.js, escanearE; ESTADO.md.
```

### 04 Fotogrametria e reconstrução densa

```text
O motor atual combina descritores RootSIFT, correspondência, estimação de câmeras, ajuste de feixes e
escultura por silhuetas. Esta última não representa bem concavidades invisíveis ao contorno. O ganho
decisivo virá de estimar profundidade observada.

Estratégia de motores complementares
Motor                         Uso proposto                                      Condição de aceite
Silhueta / SDF atual          Rápido, poucos detalhes, fundo uniforme,          Preservar regressões e rotular
                              fallback                                          hipóteses
SfM atual                     Poses de câmera e nuvem esparsa em fotos          Reprojeção e conectividade verificadas
                              com textura
MVS denso (avaliar            Mapas de profundidade, concavidades e             Comparação no mesmo dataset,
COLMAP)                       superfícies com textura                           licença e GPU verificadas
Fusão TSDF / Poisson          Integrar profundidades em superfície e            Não preencher regiões ausentes como
(avaliar)                     malha                                             se fossem medidas
NeRF / Gaussian Splatting     Prévia fotorealista e pesquisa de novas           Não vender render como malha
(experimental)                vistas                                            métrica pronta para impressão


Algoritmos e controles
•   Calibrar intrínsecos e distorção radial/tangencial; incorporar EXIF quando disponível e normalizar
    coordenadas. Usar detecção de degenerescência (pouco paralaxe, plano dominante, rotações sem
    translação).
•   Melhorar correspondências com verificação geométrica, filtragem robusta, seleção de pares por
    vizinhança e recuperação de imagens desconectadas; evitar custo quadrático desnecessário.
•   Para nuvem densa, avaliar consistência de profundidade entre vistas, filtragem de outliers,
    normalização de cor e fusão com máscara. Manter mapa de visibilidade por face e versão dos
    parâmetros.
•   Comparar todos os motores com os mesmos gabaritos; adicionar suporte CPU ou modo reduzido caso a
    GPU não seja compatível. O backend denso deve ser opcional até estar homologado.
Aceite experimental: melhorar o BMO texturizado em relação à referência histórica, sem piorar o robô
controle nem apagar cavidades/aberturas legítimas. Não fixar metas comerciais sem medir uma nova linha
de base.
Base de evidência: fotogrametria.py, linhas 142–475 e 492–771; ESTADO.md, registros 02–06/12. MVS e TSDF são propostas, não
capacidades homologadas.
```

### 05 Geometria, medidas e evidência

```text
Reconstruir uma forma plausível é diferente de medir um objeto. A característica mais valiosa do SCAN3D é
a distinção observado / inferido / desconhecido, que precisa acompanhar todas as transformações.

Metrologia e controle geométrico
•   Definir sistema interno em milímetros e convenção de eixos (Y para cima no motor; converter para Z-up
    quando exigido pela exportação). Permitir régua, dois pontos de escala, marcador calibrado e múltiplas
    cotas com tolerância declarada.
•   Se nenhuma escala for fornecida, rotular unidades como relativas ou estimadas. Se cotas conflitarem,
    mostrar residual por medida e pedir revisão, evitando distorção silenciosa do modelo. Guardar valores
    antes e depois de ajuste.
•   Exibir precisão dimensional por eixo, distância ponto-superfície bidirecional, cobertura observada,
    consistência de normais e erro em regiões críticas. Diferenciar incerteza calibrada de um indicador
    heurístico.
•   Preservar contornos, fendas e cavidades; o fechamento de buracos deve ser reversível e classificado
    como reconstrução inferida. A retificação de planos precisa de prévia, limiar de desvio e proteção de
    quinas e curvas.

Mapas de evidência e comparação
Reforçar o modo de cores já existente com legenda, seleção por fonte, tooltip por face e visibilidade das
câmeras. Depois de suavizar, remesh ou pintar, propagar a evidência por projeção ao original; faces novas
devem permanecer inferidas/desconhecidas. Exportar uma cópia técnica com metadados; STL por si só não
conserva cores, evidências ou unidades explicitamente.
Criar painel de comparação antes/depois, distância assinada, cortes transversais e vistas sobrepostas. No
alinhamento com o professor, medir separadamente erros antes e depois de alinhar, pois alinhar escala e
posição pode esconder desvio dimensional.

Critérios de aceite
Gabarito de cubo, esfera, placa com furo, cavidade profunda e objeto assimétrico: relatar erros sem
mascarar superfícies não observadas; impedir que a edição converta faces hipotéticas em observadas.
Exportar e reimportar preservando tamanho dentro da tolerância do perfil escolhido.
Base de evidência: reconstrucao.py, linhas 234–273; retificar.py, linhas 36–151; INTERFACE.md; laco_professor_aluno.py, nota().
```

### 06 Modelagem, edição e impressão

```text
O programa já combina modelagem por campos de distância, edição Blender, pincéis e fatiamento. A
proposta é conectá-los em um fluxo sem perda de informação.

Edição e engenharia
•   Manter um original imutável, uma pilha não destrutiva de operações, versões nomeadas e undo/redo
    persistente. Unificar seleção de objetos, peças, vértices, arestas e faces entre abas. Permitir isolamento,
    bloqueio, grupos e medidas.
•   Evoluir pincéis puxar, empurrar, alisar, achatar e inflar: raio em mm, intensidade, simetria configurável,
    pressão opcional, controle de topologia e desfazer. Verificar interseções e deformações antes de
    exportar.
•   Adicionar recorte por plano, reparo de malha guiado, remoção de ilhas, normais, espessura mínima,
    furos e fechamento explícito. Diferenciar malha fechada de malha realmente imprimível; verificar auto-
    interseção e volume.
•   CAD paramétrico opcional para peças mecânicas: primitivas dimensionadas, restrições geométricas,
    encaixes e folgas. Avaliar kernel B-Rep externo e conversão malha→CAD sem prometer precisão
    automática.

Preparação de impressão — preservar, não duplicar
O histórico separa a Impressora 3D como outro programa. Manter exportação e fatiador existente no
SCAN3D, com opção de transferir peça por contrato versionado ao gerenciador dedicado. A transferência
deve confirmar unidades, eixos, perfil e versão. Não iniciar impressão automaticamente.
Os resultados históricos de inversão mostram paredes finas com 91,67% de contorno e 93,78% de casca
coberta no SCAN3D; a ponte de teste registra 100% de linhas ancoradas. Já o suporte de celular registra 0%
de ancoragem em ambos os fatiadores nesse comparativo. Investigar se a métrica é aplicável e revisar
preenchimento ancorado, vazios, paredes finas, colisão, fluxo e tempo estimado. Só depois validar
fisicamente em uma máquina real com perfil confirmado.
Aceite: modelo escaneado → edição → inspeção → exportação → reimportação sem escala errada;
fatiamento comparativo com gabaritos e revisão humana do G-code antes de qualquer uso físico.
Base de evidência: modelagem.py; fatiador.py; app/web/modelar.js, puxar.js e preparar.js;
testes/resultados/inversao_blu3_direct.md; ESTADO.md de 07/12.
```

### 07 Rastreamento, robótica e integrações

```text
O rastreamento não serve apenas para recortar vídeo: é uma oportunidade de reconstruir objetos
articulados e fornecer geometria confiável aos demais programas.

Rastreio e segmentação
•   Ampliar o rastreador atual de fluxo óptico e modelo com previsão temporal, redetecção e medida de
    confiança. Avaliar Kalman e associação de detecções, sem substituir o rastreador aprovado até
    comparar casos equivalentes.
•   Segmentar fundo complexo com caixa, clique, múltiplas sementes e correções manuais. Estudar
    máscaras temporais e propagação com consistência entre quadros; tratar objetos finos, transparentes,
    arames e partes vazadas.
•   Separar movimento da câmera do movimento do objeto. Detectar mudança de forma e interromper
    fusão rígida se a pose da articulação mudou. Oferecer modo de captura por peças, com registro de
    poses.
•   Para múltiplas câmeras, calibrar cada intrínseco e extrínseco, sincronizar quadros e definir convenção
    temporal; validar associação de identidades quando houver oclusão.

Robôs e fichas de peças
O contrato ficha.py já prevê peças, pai, junta, eixo, origem e limites. Evoluir para hierarquia de
componentes, pivôs editáveis, transformação local/global e visualização articulada. Exportar GLB com
extras e, como experimento, URDF/SDF para simulação. Modelos de interior, motores e juntas invisíveis
devem ser hipóteses identificadas, nunca fatos inferidos de uma superfície externa.
Criar adaptadores para ROBOFICINA, OTA, Ocrota, CIS e GEP. Cada integração deve declarar versão do
esquema, disponibilidade, entradas/saídas e mensagens de falha; a ausência de um programa irmão não
pode impedir o escaneamento básico. PRISMA, METRIA, GEOMETRA, MECANIKA e NEXO constam da
intenção original: confirmar contratos efetivos antes de implementar dependências.

Aceite
Rastrear um robô rígido e outro com partes móveis, registrar perda/reaquisição, exportar peças com
transformação correta e reproduzir poses. A bateria difícil histórica de 19/40 deve ser recriada para medir a
melhora sem trocar o conjunto de avaliação.
Base de evidência: rastreio.py, escanear.py; INTERFACE.md, ficha de robô; ESTADO.md, objetivos e testes de vídeos reais.
```

### 08 Aprendizagem e bancada de qualidade

```text
Transformar os laços recuperados em funções reais do produto não significa retirar a bateria de testes. O
professor/aluno deve operar sobre gabaritos, produzir evidências e gerar candidatos de configuração, sem
modificar automaticamente a versão aprovada.

Problemas observados no laço
A função nota() calcula distâncias nos dois sentidos, mas dentro_pct mede sobretudo a cobertura
verdade→aluno. sem_regressao() controla esse percentual. Uma malha com excesso de volume pode
passar no critério principal; a média de sobra só entra como desempate local. O cache de verdade é um
argumento mutável indexado por pasta, podendo reter dados obsoletos quando gabaritos mudam. O laço
pula controles sem nota ao comparar candidatos, embora a meta final já exija todos os casos.

Plano de evolução
•   Criar catálogo de datasets: sintético com verdade 3D; real com medidas ou referência independente;
    difícil sem verdade completa; treino, validação e teste cego separados. Versionar hash, licença,
    calibração e parâmetros.
•   Usar métricas de precisão e cobertura a uma tolerância, F-score, erro dimensional, percentil 95 da
    distância, reprojeção, topologia, tempo e pico de memória. Definir vetos para buracos, escala errada e
    regressão em controles críticos.
•   Executar candidatos em processo isolado com seed, limites de tempo/memória, logs e snapshot da
    configuração. Guardar parâmetros aceitos por modalidade de captura; comparar baseline e candidato
    em banca fixa antes de promover.
•   Converter críticos em especialistas verificáveis: captura, segmentação, câmera, malha, metrologia,
    desempenho, segurança e UX. Registrar número de verificações reais, não contar simulações como
    agentes independentes.
•   Criar tela Calibração com histórico, comparação por caso, pior região, botão iniciar/pausar/cancelar,
    checkpoint, promoção manual e rollback. Evitar chamar histórico de homologação atual.
Aceite: um candidato que aumenta cobertura mas cria geometria excedente deve ser recusado. Reinício
retoma checkpoint consistente. Uma amostra sem nota ou com arquivos alterados não pode declarar
sucesso.
Base de evidência: ferramentas/laco_professor_aluno.py, nota(), ciclo(), salvar_estado(); qualidade/calibracao.py;
app/web/calibracao.html.
```

### 09 Experiência do usuário e ensino

```text
A interface recuperada usa Three.js, abas de edição, guia por balões e manual. O foco deve ser um fluxo
único e claro, com ferramentas avançadas acessíveis sem sobrecarregar iniciantes.

Fluxo recomendado
Etapa                         Tela e comportamento
1. Novo projeto               Tipo de objeto, unidade, objetivo (réplica, medição, visualização ou impressão).
2. Captura                    Importar fotos/vídeo, revisar qualidade, máscaras, cotas e cobertura.
3. Reconstrução               Escolher rápido/equilibrado/detalhado; progresso real por fase, pausa/cancelamento.
4. Conferência                Vistas, evidência, nuvem, erro dimensional, áreas desconhecidas e comparação.
5. Modelagem                  Edição, pincéis, peças, reparo e histórico não destrutivo.
6. Exportação                 Formato, unidades, validação e destino; imprimir apenas por ação explícita.


Melhorias específicas
•   Unificar os visualizadores e seus atalhos; manter grade, eixo, régua, enquadrar, ortográfico/perspectiva,
    corte e vista frontal/lateral/superior. Liberar recursos WebGL de cenas descartadas e testar perda de
    contexto.
•   Revisar layout e tooltips em todas as abas, com tema escuro consistente, contraste acessível,
    navegação por teclado e escala de interface. Diferenciar botões ativos, indisponíveis e experimentais;
    mostrar causa de indisponibilidade.
•   Modo aula: usar exemplos reais do próprio software, com etapas de captura, silhueta, fotogrametria,
    escala, evidência, edição e exportação. Exercícios de cubo e objeto côncavo, com gabarito e explicação
    do erro.
•   Modo avançado: expor parâmetros do motor, prévia e diffs; ter restauração de padrões. PT-BR padrão
    e inglês integral com catálogo de strings, incluindo erros e instaladores.
Aceite: um iniciante deve conseguir gerar e exportar um gabarito sem linha de comando; capturas reais e
teste de todas as telas em resoluções suportadas. Desktop local é o padrão; celular para captura remota
fica como extensão opcional, não requisito já existente.
Base de evidência: app/web/index.html, tema.css, tour.js, manual.html, app.js, modelar.js, puxar.js, preparar.js; protocolo seções 8–
13.
```

### 10 Segurança, desempenho e dados

```text
O servidor local já utiliza loopback (127.0.0.1), valida tamanho do corpo e possui função de caminho seguro
para arquivos servidos. Isso é uma boa base, mas não é uma auditoria de segurança concluída.

Risco observado no código                               Correção proposta / critério
TAREFAS em memória e thread por requisição              Fila limitada, estados queued/running/failed/cancelled, TTL e
(servidor.py 165–313)                                   persistência. Testar dezenas de pedidos e cancelamento.
sessao.json lido e escrito fora de trava por sessão     Transação ou escrita atômica e lock por UUID; impedir
(215–295)                                               rodadas duplicadas e perda de entradas simultâneas.
Caminhos locais fornecidos na API; não há               Autorização local por sessão e seleção explícita de arquivos;
validação de Origin/token no trecho HTTP (448–          validar Host/Origin e escopo dos caminhos. Não expor a rede
516)                                                    por padrão.
Upload até 80 MB, base64, respostas com malhas          Limites por arquivo/pixels/duração e quota total, streaming
inteiras                                                ou blobs binários, paginação de tarefas e descarte de buffers.
FG.RETIFICAR é parâmetro global alterado na             Configuração imutável por execução e isolamento de
tarefa (275–291)                                        processos; testar sessões concorrentes.
app.js usa innerHTML para info e links                  Auditar origem de strings, renderizar texto por
                                                        textContent/DOM, restringir URLs e aplicar CSP.


Desempenho e recuperação
Dimensionar memória de grades SDF: 256³ float32 é 64 MiB por campo, mas múltiplos campos,
coordenadas e malhas elevam o pico. Planejar níveis de detalhe, chunks, perfis CPU/GPU, medição de
RAM/VRAM, cache por etapa e fila com orçamento de recursos. Na máquina de referência informada (32
GB RAM e GPU de 12 GB), medir primeiro; não assumir que todo backend utilizará a GPU.
Guardar manifesto, logs rotativos sem dados sensíveis, verificação de integridade, snapshots de sessão e
backup exportável. Fazer testes de arquivo corrompido, disco cheio, falta de energia, colisões de sessão e
reinício. Erros devem apresentar código, etapa e recuperação, sem caminhos pessoais desnecessários.
Base de evidência: app/servidor.py; app/web/app.js; scan3d/modelagem.py RES_MAX; análise estática, riscos ainda não
reproduzidos por testes de exploração.
```

### 11 Distribuição, GitHub e licenças

```text
O inicializador BAT e o script Python são úteis para desenvolvimento, mas não atendem ao requisito de
instalador final. A entrega deve operar localmente sem exigir Python, compiladores ou configuração manual
de caminhos.

Empacotamento e publicação
•   Preparar runtime Python e dependências nativas por plataforma; avaliar wrapper desktop com
    WebView2 no Windows e alternativas equivalentes no Linux/macOS. O servidor deve iniciar em
    loopback e encerrar com a janela; detectar porta ocupada e oferecer diagnóstico. Não anunciar suporte
    ARM64 antes de validar.
•   Criar pipeline GitHub Actions com matriz Windows/Linux/macOS, lock de dependências e smoke tests
    de artefatos. Gerar executável e instalador reais, com progresso, idioma, atalhos, reparo, atualização,
    backup, rollback e desinstalação.
•   Isolar binários opcionais (Blender/COLMAP) e verificar licença, fonte, versão e integridade. Oferecer
    instalador seguro ou configuração do caminho de um programa instalado; declarar limitações se não for
    redistribuível.
•   Criar index.html na raiz como vitrine responsiva, bilíngue, com requisitos e detecção de SO/arquitetura.
    Botões de download somente apontam para Releases existentes e testadas. Inserir prints reais, manual,
    contato confirmado e autoria.

Referências externas
O lote 03 registra seis projetos externos: Phobos, Blender Photogrammetry Importer, Speed Camera, Multi-
Camera Live Object Tracking, YOLOv7 Object Tracking e Kalman Filter Multi Object Tracking. Catalogar
commit, licença e utilidade antes de uso. A documentação de recuperação registra licenças BSD, MIT,
Apache, GPL e AGPL; confirmar cada licença e dependências na origem, sobretudo antes de combinar
código ou redistribuir pesos.
Não versionar vídeos pessoais, modelos privados, caches, ambientes virtuais, G-code histórico volumoso ou
tokens. Guardar dados fora da instalação e usar Releases para binários. A licença do próprio SCAN3D
precisa de decisão expressa do autor.

Aceite
Instalar e desinstalar em ambiente limpo sem ferramentas de desenvolvimento; atualizar preservando
projetos; abrir com ícone próprio e testar link de download real. Um build bem-sucedido não comprova
homologação.
Base de evidência: Protocolo seções 3–8, 14–17, 20–23; LOTE03.md e INDICE_ORIGINAL.md; README.md no commit b5b959e.
```

### 12 Homologação e testes

```text
Nesta revisão, foram executadas verificações reais apenas sobre o pacote local de integração, além da
inspeção de fontes no GitHub. Não se atribui aprovação ao programa completo.

Verificação nesta revisão                                   Resultado
AST dos scripts Python do ZIP lote03                        23/23 aprovados — sintaxe, não execução.
node --input-type=module --check                            11/11 aprovados — sintaxe, incluindo vendor.
unittest: teste_calibracao_integrada                        6/6 aprovados.
unittest: teste_inicializacao                               3/3 aprovados.
iniciar_scan3d.py --check no ZIP isolado                    Reprovado para arranque: 20 módulos do núcleo
                                                            ausentes no ZIP, conforme esperado para sobreposição.
Consulta GitHub no commit b5b959e                           Núcleo consultado; app/servidor.py retornou 404 nessa
                                                            referência.
Execução fim a fim, GPU, Blender, impressão, UI e           NÃO TESTADO.
instaladores


Bateria mínima a construir
•   Unitários: geometria, escala, projeção, formatos, validação de parâmetros, máscara, cache e
    recuperação. Integração: foto única, conjunto multivista, vídeo, reedição, calibração e exportação.
•   Regressões: preservar os 67 ataques históricos, 200 casos de estresse, 40 de rastreio difícil, 20 da janela
    e 59 de impressão como conjuntos versionados; reexecutar antes de usar números como atuais.
•   Adversariais: entradas vazias e gigantes, NaN, formatos corrompidos, symlink, origem HTTP não
    autorizada, concorrência, disco cheio, perda de GPU, interrupção de tarefa e arquivos antigos.
•   Validação real: objetos com paquímetro ou referência independente; comparar fotos repetidas e
    múltiplas sessões; medir precisão, cobertura, erro de escala e tempo. Registrar plataforma, hardware e
    hashes.
Portão de aprovação: todos os requisitos aplicáveis do protocolo devem estar aprovados; nenhuma falha
impeditiva; evidências reais anexadas. Resultados sintéticos, testes de sintaxe e histórico não substituem
execução real.
Base de evidência: Comandos executados em 12/12/2026 no ambiente local de análise; ESTADO.md para números históricos;
protocolo seções 18–22.
```

### 13 Roadmap e ordem de execução

```text
Prioridades propostas: P0 = bloqueia consolidação; P1 = valor central; P2 = ampliação após baseline; P3 =
pesquisa. Não são estimativas de prazo nem funcionalidades já entregues.

Ordem /             Trabalho                                              Evidência de conclusão
prioridade
01 · P0             Consolidar Git + ZIP, dependências e                  Checkout limpo executa gabarito
                    configuração                                          completo.
02 · P0             Fila, sessão persistente, limites e segurança local   Sem perda de sessão; testes de
                                                                          concorrência e entradas.
03 · P0             Reexecutar baterias e criar baseline reproduzível     Relatório por caso, hash e ambiente.
04 · P1             Assistente de captura, máscaras e seleção de          Entradas revisáveis e ganho medido.
                    vistas
05 · P1             Calibração de câmeras, SfM robusto e protótipo        Melhora em concavidades sem
                    MVS                                                   regressão.
06 · P1             Metrologia, evidência e edição não destrutiva         Mapa por face, cotas e exportação
                                                                          íntegra.
07 · P1             Professor/aluno operacional e feedback                Treino/teste separados, promoção e
                                                                          rollback.
08 · P1             Interface unificada, PT/EN e modo aula                Fluxo iniciante completo e capturas reais.
09 · P2             Integrações robótica, CAD e Impressora 3D             Contratos versionados, testes e fallback.
10 · P2             Instaladores, CI, releases e index                    Instalações limpas homologadas por
                                                                          plataforma.
11 · P3             Multicâmera, reconstrução dinâmica, NeRF/GS           Prova de conceito com limitações claras.


Primeiro marco
Obter uma versão de desenvolvimento integral que execute escaneamento por fotos, visualize evidência,
permita edição e exporte STL. Em seguida, medir a linha de base e promover a reconstrução densa somente
após comprovação. Nenhuma remoção de recurso original sem justificativa e regressão.

Fontes e limites da revisão
Repositório: github.com/douglascorreacavasso/SCAN3D; commit de referência
b5b959eab1fc4c28984bd15a06249e6de3c40b03. Pacote local SCAN3D_recuperacao_lote03.zip (68
arquivos), incluindo ESTADO.md, INTERFACE.md, MANUAL_SCAN3D.md, LOTE03.md, servidor, ferramentas,
testes e relatórios. Protocolo Universal, 25 seções, fornecido pelo autor. Os RAR originais não foram
reextraídos nesta revisão; os vídeos de ideias ainda não foram enviados. A revisão não é auditoria integral
de todos os 20 motores, nem pesquisa comparativa externa atualizada; as propostas de novos algoritmos
são recomendações de engenharia a validar.
```

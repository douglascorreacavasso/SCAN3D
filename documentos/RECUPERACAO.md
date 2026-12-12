# SCAN3D — documentação técnica e histórico consolidado

Autor: Douglas Corrêa Cavasso. | 2026-12-12

## Lote 09 — consolidação da interface, fontes e limpeza (12/12/2026)

**Fonte oficial: este repositório.** Publicados 39 arquivos recuperados de app/, ferramentas/ e testes/, incluindo servidor com fila, sessões e cache de características, interface original completa, Three.js offline e sua licença, ferramentas de calibração e testes. Comparação dos 39 hashes de blobs com o pacote local: 39/39 iguais. Commits f1989cd e 1bfacfc. O núcleo canônico scan3d/ e módulos de qualidade já estavam publicados; não se introduziram novas cópias de motores.

Reexecutados localmente 26 testes da sobreposição original lote06: 26 aprovados em 1,626 s, incluindo RootSIFT sobre imagens sintéticas e servidor HTTP com motores simulados. Não foi executado um checkout completo com os motores reais, Blender, GPU ou instaladores. A publicação da interface resolve a divisão dos fontes; não significa homologação final. A página index.html de apresentação na raiz ainda não existe.

O texto do diagnóstico foi integrado no lote 08. Os registros legados de estado, contratos, manual, referências e log de testes também foram preservados como seções deste documento, com identificadores locais de usuário generalizados. Os 20 arquivos gerados de testes/resultados/ (G-code, relatórios JSON/MD e perfil histórico) não foram republicados: são resultados históricos dos RAR originais, não fontes do programa. Os scripts que geram resultados permanecem versionados; a reprodução do comparativo histórico depende de modelos, perfil e ferramentas externos. Dados, vídeos e modelos privados continuam fora do Git público.

A biblioteca do ChatGPT não é repositório de desenvolvimento. O procedimento é consultar o Git, trabalhar temporariamente, testar, publicar, conferir hashes e retirar cópias temporárias da biblioteca. Nenhum ZIP intermediário será publicado como fonte paralela.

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


## Registros legados preservados — consulta histórica

Os textos a seguir descrevem versões antigas e não são instruções atuais de instalação. As referências a caminhos locais são históricas. O estado corrente e as ações mais recentes estão no início deste documento.

### ESTADO.md — registro legado

# SCAN3D — visão, rastreio e modelagem 3D (17/11/2026)

*Escrito pelo Claude. É infraestrutura minha, não aprendizado do Nerael. Todos os números abaixo foram medidos **fora do Nerael** (scripts do próprio SCAN3D), quase todos com **gabarito sintético** (forma verdadeira conhecida).*

## O que o doug pediu
Quatro habilidades de visão — rastreio de objeto, contorno, rastreio geométrico (linhas da estrutura em 3D) e reprodução 3D a partir de um ou mais ângulos, espelhando os lados — mais um motor de modelagem 3D especializado (Blender por dentro, formatos de CAD como DXF, nível mínimo do Paint 3D), juntos para escanear um robô inteiro por vídeo e simular. Servir OTA, Ocrota e ROBOFICINA. Depois (05:08) a análise com PRISMA/METRIA/GEOMETRA/MECANIKA/NEXO e a etiqueta observado/inferido/desconhecido.

## Onde está
| O quê | Caminho |
|---|---|
| Programa (pacote Python) | `E:\PROJETOS NERAEL\34 - SCAN3D – visão, rastreio e modelagem 3D\PROGRAMA\scan3d\` |
| Como chamar (para ROBOFICINA, OTA, Ocrota) | `E:\PROJETOS NERAEL\34 - SCAN3D – visão, rastreio e modelagem 3D\INTERFACE.md` |
| Estado e o que falta | `...\34 - SCAN3D...\ESTADO.md` |
| Testes | `...\PROGRAMA\testes\bateria_ataques.py`, `estresse_200.py` |
| Laço de críticos | `...\PROGRAMA\ferramentas\laco_scan3d.py` + ficha `FORJA\EXECUTOR_SEM_CLAUDE\FILA\scan3d_laco_criticos.json` |
| Réplicas na galeria do aval do CIS | `E:\CIS_TESTE_DESAFIOS\saidas\_robos3d\` (itens 453 a 459 da tela `saidas\_aval\index.html`) |
| Grafo de aprendizado (contrato GEP V1) | `E:\NERAEL_GEP\scan3d.gep.sqlite` |
| Python | `.venv` do ARCH-NEURAL (numpy, OpenCV 5, scipy, scikit-image). **Nada foi instalado nem baixado.** |

## O que foi feito (e como cada parte reaproveita o que já existia)
| Parte | O que faz | Reaproveita |
|---|---|---|
| `modelagem.py` (motor 3D) | Formas (esfera, caixa com canto redondo, cilindro, cápsula, toro, cone, torno), extrudar desenho PNG ou DXF, **inflar** (o "3D doodle" do Paint 3D), juntar/cortar/interseção/juntar suave, **oco com parede**, espelhar, receita JSON. Malha **sempre fechada**. Exporta STL, OBJ (cor + grupos), PLY, **DXF R12** (3DFACE e contornos 2D), e lê STL e DXF 2D (LINE, LWPOLYLINE, POLYLINE, CIRCLE, ARC). | scikit-image (cubos marchantes) |
| `contorno.py` | Separa o objeto do fundo, contorno em nós (sem virar casca convexa), camadas de cor (casca, tela, olhos). Fundo limpo: sozinho. Fundo bagunçado: com caixa ou clique. Vão grande (entre as pernas, alça) fica aberto. | máscara do CIS (`separar.mascara`) + GrabCut do OpenCV |
| `rastreio.py` | Segue o objeto no vídeo quadro a quadro (fluxo óptico + modelo + busca na imagem toda quando perde), mapa de calor do movimento. Lê um quadro por vez (nunca o vídeo todo na memória). | ideia do OTA (`verdades.achar_movimento`) |
| `linhas.py` | Retas (LSD), **pontos de fuga** e foco da câmera, **elipses** (rodas, olhos, arco do fone) com inclinação, **eixo de simetria**, quinas da malha em DXF. | OpenCV |
| `reconstrucao.py` | 3D de 1 ou mais fotos: escultura por silhuetas + **vistas espelhadas** (simetria) + inflar quando só há um ângulo; ajusta escala/centro/ângulo de cada foto; cor por ponto; **evidência** (observado / inferido pelo espelho / desconhecido); **medidas com incerteza**. | — |
| `escanear.py` | Vídeo girando → malha: rastreia, recorta, acha a volta (aparência + silhueta, para meia volta não enganar em robô simétrico), acha a frente (silhueta mais simétrica), reconstrói, camadas, quinas em DXF, `contrato_geometria.json`. | todas as peças acima |
| `ficha.py` | Formato combinado com a ROBOFICINA: ficha JSON de peças → peças nomeadas (GLB, OBJ, STL fechado ou oco, visor.json) + **nota de fidelidade por vista** contra a foto. | motor acima |
| `blender.py` | **Blender 2.93 por dentro**, sem janela: remesh, suavizar, reduzir, espessura, conferência de impressão (arestas soltas e buracos, como a caixa 3D Print), exportar STL/OBJ/GLB/FBX/PLY/DXF, desenhar com o Cycles (placa de vídeo se houver, senão o processador). A cor volta depois do remesh. | Blender portátil do D: |
| `galeria.py` | Publica cada réplica no aval do CIS: foto à esquerda, visor 3D que gira à direita, botões Cor / Evidência / Malha e vistas. | tela de aval do CIS (`aval_cis.montar` lê as pastas `_robos3d`) |
| `aprendizado.py` | Episódios, nós e variáveis no grafo GEP; o aval do doug na galeria vira `douglas_feedback`. | `FORJA\CONTRATO_GRAFO_PROGRAMAS\gep.py` |
| `laco_scan3d.py` | 21 críticos julgam a reconstrução de 5 robôs de gabarito; o laço refaz e só guarda o que sobe; roda pelo executor. | motor de críticos do VID&A (`nucleo\criticos.py`, `nucleo\laco.py`), calibrado |

## Números (fora do Nerael)
- **Bateria de ataques: 67 de 67** (arquivo vazio, PNG quebrado, vídeo de lixo, CON, nome com ../, resolução de 10 bilhões, NaN, STL/DXF/GLB quebrados, ficha com 201 peças...). `bateria_ataques.json`.
- **Estresse com gabarito: 183 de 200** (`estresse_200.json`/`.log`; a 1ª rodada deu 176 e está em `estresse_200_rodada1.*`):
  - modelagem 20/20 (malha fechada, STL de ida e volta idêntico);
  - reconstrução de fotos 49/50 (1, 2, 3 ou 5 fotos; ângulo com erro de ±6°);
  - rastreio 38/40 (falham 2 com fundo de textura + ruído/oclusão);
  - geometria 28/30 (foco da câmera com erro de 17% num caso; uma elipse não achada);
  - contorno 35/40 (BMO verde-água em fundo de textura e o WALL-E de arame);
  - **escanear por vídeo 13/20** (era 6/20 antes de hoje): volta inteira em geral bem; arco de só 100° deixa a profundidade solta (as costas não aparecem) e 1 caso quebrou ("as fotos não concordam").
- Rastreio em vídeo de teste com oclusão: erro médio 2,9 px, máximo 7,1 px, 12 ms por quadro.
- Escaneamento do EMO de gabarito girando 360°: 154 × 128 × 66 mm contra 160 × 128 × 69 reais, fidelidade 91,8%, 82% da superfície observada.
- Laço de críticos: 1ª nota 0,57 (piores: profundidade ~20%, superfície com degraus, quinas a mais).
- Blender: remesh + suavizar + reduzir + 2 renders em 10,5 s na placa (CUDA); malha final sem buraco nem aresta solta.

## Réplicas das fotos reais (galeria do aval, itens 453 a 459)
Feitas com 1 foto cada (ângulo e altura estimados por mim, escrito em cada item): EMO no skate, EMO do TikTok, Eilik branco, Eilik DQ laranja, BMO (vídeo 7, com caixa), Loona (vídeo 5, com caixa), mais o escaneamento do EMO de gabarito girando. Com 1 foto: 35-44% da superfície observada, o resto inferido pelo espelho ou desconhecido; larguras batem com as fichas (EMO 99 mm x 95 real; Eilik 107 x 108), profundidades não (chute). O doug avalia na tela do aval (veredito, etiquetas, caixas) e isso volta para o grafo.

## O que ainda NÃO está como o doug quer (honesto)
1. **Uma foto só não dá 100%.** A profundidade vem do "inflar" e sai marcada como desconhecida (vermelho no modo Evidência). Para chegar perto de 100% precisa de vídeo girando ou fotos de vários lados — exatamente o que o `escanear` faz, mas **os vídeos originais dos robôs foram apagados** depois da ROBOFICINA de 16/11 (só ficaram 1.791 quadros soltos). Com os vídeos de volta (Baixador V6) dá para escanear os robôs de verdade.
2. **Câmera em perspectiva**: a reconstrução usa câmera "fraca" (sem perspectiva). Foto de perto (celular a 20 cm) deforma. Os pontos de fuga já medem o foco, mas ainda não entram na reconstrução.
3. **Fundo bagunçado** precisa de caixa ou clique no primeiro quadro; o mini WALL-E de arame na mão ainda recorta mal.
4. **GEOMETRA (CAD paramétrico)**: o motor é de malha/campo de distância, não de sólidos paramétricos com cotas e restrições (FreeCAD/OpenCASCADE não estão no PC; instalar precisa do aval do doug).
5. **Interior**: a câmera não vê dentro; o contrato marca o interior como desconhecido.
6. **Tela tipo Paint 3D com janela**: não foi feita; hoje é biblioteca + linha de comando + visor na galeria. A ROBOFICINA chama o motor pela ficha.
7. O laço de críticos está na fila do executor, mas o executor roda um trabalho pesado por vez e está com o Orfeu (lote 1121 de 2457); o laço começa quando a vaga abrir.
8. O servidor do CIS teste aberto na porta 8797 é antigo e não tem a rota do aval; num servidor novo da mesma pasta a tela mostra os itens 3D (testei na 8796 e fechei).


## Continuação 18/11 (madrugada)
- **Janela tipo Paint 3D** (atalho **SCAN3D** na Área de Trabalho, ou `INICIAR_SCAN3D.bat`; porta 8841): abas Modelar (formas, desenho que vira 3D por inflar ou extrudar, juntar/cortar, oco, espelho), Foto → 3D (caixa ou clique, segunda foto opcional, modo Evidência), Vídeo → 3D (vídeo ou pasta de quadros, com progresso) e Linhas e eixos. Tudo baixa STL/OBJ/PLY/DXF. Testada no navegador; ataques contra o servidor da janela: **20 de 20**.
- **Escanear por vídeo**: achei a causa principal das falhas — o rastreio lia o giro como "encolher" e o recorte cortava o robô. Corrigido (caixa do recorte com o tamanho do 1º quadro e folga; recortes com altura fora do normal descartados). BMO de teste girando: 111 × 122 × 59 mm contra 114 × 124 × 54 reais (antes quebrava).
- Estresse de novo: **183 de 200** (escanear 13/20: agora os de volta inteira erram só a profundidade em 19–36%, antes erravam a largura também; os de arco de 100° continuam com profundidade solta).
- **Perspectiva da câmera**: entrou como opção (`foco_px` ou `campo_de_visao` nas fotos). No teste com câmera perto não melhorou de forma geral (BMO 88,1→86,0; Eilik 86,4→87,7; EMO 77,6→76,3), então fica **desligada por padrão**.
- **Fechar as costas** quando o vídeo só mostra a frente: melhora a profundidade mas baixa a silhueta em ângulos novos (Loona 83,5→74,5): **desligado por padrão** (opção `fechar_costas=True`). Regra "só fica o que sobe".
- **Continua sozinho pelo executor** (retoma depois de reiniciar): `scan3d_laco_criticos` (21 críticos, prioridade 5), `scan3d_aprender_aval` (aval do doug → grafo, de hora em hora), `scan3d_estresse_200_18nov` (assumido).

## Contexto e histórico (22/11/2026)

*Escrito pelo Claude em 22/11/2026 (pedido do doug: cada trabalho na pasta do seu projeto, com contexto e histórico nela). Infraestrutura minha, não aprendizado do Nerael.*

- **Item da lista de domingo:** fora da lista
- **Estado em 21/11 (levantamento):** existe. 17/11 (17NOV_scan3d_visao_modelagem).
- **Programa:** `E:\PROJETOS\SCAN3D\PROGRAMA`
- **Trabalhos do executor ligados a este projeto:** `scan3d_aprender_aval` (esperando), `scan3d_estresse_200_18nov` (esperando), `scan3d_laco_criticos` (esperando)
- **Relatórios:** `%USERPROFILE%\Downloads\RELATORIOS_SAIDA_CLAUDE_[identificador local]` (pastas com a data e o nome do projeto).

### Histórico (mais novo em cima)
- 07/12 (item 8 do doug): **revisão sem erro** (ataques_impressora 59/59, ataques_janela 20/20, bateria_ataques 67/67, console limpo em todas as abas); doug dá o SCAN3D como completo se não houver erro. **Design novo**: `app\web\tema.css` (tema escuro igual ao da Impressora 3D, abas numa linha, laranja só nas ações, balões escuros; para voltar ao claro, tirar a linha <link> do index.html) e fundos das cenas 3D escuros (app.js, preparar.js, puxar.js, modelar.js; backups .antes_design_07dez). Teste do BMO: textura_48 continua 26,5% (teto da silhueta 43%); a ROBOFICINA (modelo aberto) segue melhor. A Impressora 3D NÃO é mais o SCAN3D: virou programa próprio em `E:\PROJETOS\Impressora 3D` (porta 8862), usando o mesmo fatiador.py. Peças 'tri' que as baterias deixavam no Modelar foram apagadas.
- 07/12: doug confirmou o nome **TwoTrees BLU-3 V2 i3** (i3 = estrutura estilo Prusa i3; não muda o fatiamento) e a extrusora DIRETO NO BICO (retração 1,5 mm @35 fica o padrão); nome atualizado nas telas. **Pontes** no fatiador: miolo sólido sobre o vazio ganha linhas na direção que apoia nas duas pontas (entra 2 linhas no pilar), fio redondo 0,95 × bico 0,4, 25 mm/s; peça de ponte 0% -> 100% das linhas ancoradas (igual ao PrusaSlicer), nada piorou, ataques 59/59. Régua nova no teste de inversão: ponte_ancorada_pct. Backup `fatiador.py.antes_pontes_07dez`. Página em Feedbacks pasta 21 (4 itens). Falta: preenchimento ancorado nas paredes e imprimir de verdade.
- 06/12 noite: **impressora do doug = TwoTrees BLU-3 V2** (achada em `D:\PROGRAMAS\MY_AI\08_HARDWARE_MAQUINAS_E_INTEGRACOES\TwoTrees BLU-3 V2`: manual, perfil do PrusaSlicer, driver CH340, firmware Marlin, peças de teste). "Preparar e imprimir" ganhou o seletor de impressora (BLU-3 Direct é o padrão, Bowden e genérica) com mesa 235x235x280, PLA 205/60, retração 1,5 mm, salto em Z, 1ª camada devagar, parede de fora mais devagar, começo e fim do G-code dela com purga; e o bloco "Acabamento das paredes" (costura alinhada atrás e preencher vãos). **Teste de inversão** `PROGRAMA\testes\teste_inversao_gcode.py` (G-code -> camadas -> compara com o corte da peça, e o nosso fatiador contra o PrusaSlicer 2.9.5 com o perfil dela nas 8 peças de teste): achou e corrigiu 4 coisas no fatiador: furo tapado em peça vazada (anel saía maciço), camada vazia quando o corte caía num vértice, linhas afastadas demais (fresta entre paredes e no sólido) e parede fina sem plástico (preencher vãos: casca coberta 81% -> 94%, PrusaSlicer 95%). Contorno bate 99,98–100% em 7 peças (paredes finas 91,7%, igual ao PrusaSlicer: limite do método). Resultado em `PROGRAMA\testes\resultados\inversao_blu3_direct.md`. Ataques 59/59. Backups `.antes_blu3_06dez`, `.antes_espacamento_06dez`, `.antes_vaos_06dez`, `index.html.antes_costura_06dez`. Falta: pontes com fluxo próprio, preenchimento ancorado e conferir na impressora real (o doug confirma o modelo em casa).
- 02–06/12: **o SCAN3D é principalmente ESCANEAR** (pedido do doug de 02/12: fotos e/ou vídeo → objeto 3D para imprimir; cada foto a mais melhora; medidas reais ou chutadas dão a escala). Feito (Claude, fora do Nerael): aba 📷 Escanear (principal, /api/escanear, sessão que acumula fotos/vídeos e refaz), fotogrametria própria scan3d\fotogrametria.py (câmeras de cada foto + escultura em perspectiva), scan3d\retificar.py (faces retas voltam retas), aba 🖐️ Puxar (fácil) estilo XODÓ (app\web\puxar.js). Teste ponta a ponta pelo servidor 06/12: 32 fotos do robô de gabarito → 108 × 56,8 × 38,3 mm em 127 s, STL baixa. Laço professor/aluno do BMO (ferramentas\gabarito_professor_blender.py + ferramentas\laco_professor_aluno.py; ficha do executor scan3d_laco_professor_aluno): BMO por fotos 22,3 → 26,5% da superfície dentro de 1,9 mm (tela vazada corrigida com FECHAR_BURACOS; retificar aceito); o TETO só com silhueta é 43% (tela funda, fendas) — passar disso precisa nuvem densa (COLMAP, download bloqueado; comando em PESQUISA_PROFUNDA_DOMINGO\34C); robô de gabarito 81,3% contra teto 83%. Cavar pelos raios (RAIOS_LIVRES) piorou o BMO e ficou desligado. Vídeo do BMO liso quebrava (rastreio se perde em objeto sem textura): escanear.py ganhou 'fundo liso' (recorte direto por quadro quando não há caixa) → 16,5% (teto 56%); robôs sintéticos iguais (fidelidade média 82,0 → 82,2). Impressora 'Blue V3': modelo não confirmado; nada baixado.
- 01/12 noite: **SCAN3D vira o programa da Impressora 3D** (pedido do doug). Abas novas: "Modelar (estilo Blender)" (Blender 2.93 sem janela como servidor: PROGRAMA\scan3d\blender_servidor.py + blender_vivo.py, porta 8842; seleção vértice/aresta/face, G/R/S com eixo e número, proporcional, extrudar, inset, chanfro, corte em laço, subdividir, cortar com plano, espelhar, spin, ponte, preencher, mesclar, apagar/dissolver, suavizar, duplicar, separar, juntar, normais, triangular, 20 modificadores, seguir traçado, peças e camadas, desfazer 40 passos, Home enquadra) e "Preparar e imprimir" (fatiador próprio PROGRAMA\scan3d\fatiador.py: mesa, cortar/separar/deitar/escala, camadas, paredes, 6 padrões de preenchimento, suportes por ângulo, saia/aba, G-code Marlin e 3MF em PARA_IMPRESSORA, prévia por camada). Tour de balões (web\tour.js) em todas as abas + MANUAL_SCAN3D.md e /manual.html. Bateria testes\ataques_impressora.py: 59/59 (corrigidos: limites contra travar o Blender, STL falso, nome com código, peça inexistente, importar sobrescrevendo). Prints em RELATORIOS...\17NOV_scan3d_visao_modelagem\prints_01dez; seção com prints no documento de domingo (backup E:\BACKUPS_CLAUDE\LISTA_DOMINGO_antes_scan3d_impressora_01dez.docx); pesquisa PESQUISA_PROFUNDA_DOMINGO\22B_MODELAGEM_3D_PARA_IMPRESSAO.md; atalho em Feedbacks\08 e E:\PROJETOS\Impressora 3D\ABRIR_IMPRESSORA_3D.bat.
- 01/12: Eilik escaneado de vídeo REAL de propaganda (OC88l-6MDPs, 1:27 frente e 1:28,5 costas, fundo liso): bate 97% com as duas fotos; 112 × 141 × 103 mm contra a ficha 108 × 133 × 105; 83% da superfície observada (os lados não aparecem; profundidade da ficha). Publicado na tela de aval do CIS (item 461, grupo SCAN3D). Achados para os próximos: AIBI girando em fundo escuro (OC88l 2:36–2:43, câmera gira e a cabeça mexe) e Eilik em fundo azul (mA1WEE6UalI 6:46).
- 30/11 noite: primeiro teste com os vídeos REAIS. EMO (vídeo tCXj2kBvvYI, 8:04–8:30, ele virando na mesa): melhor resultado com 3 quadros = 82 × 115 × 70 mm (real 95 × 118 × 67), mas o modelo sai partido (cabeça solta das pernas): o EMO mexe as pernas entre um quadro e outro e a câmera é de mão; o escaneamento supõe objeto rígido e câmera parada. BMO (vídeo l5ggH-YhuAw, cena do Blender 3:52–4:22): a câmera do Blender gira solta e o modelo muda (peças abrindo); o recorte pegou a barra do programa num quadro; inutilizável. Arquivos em PROGRAMA\SAIDA\reais. Reprovado no meu critério; não publiquei no aval. Caminho: vídeo de mesa giratória (robô parado, câmera parada) ou estimar a posição da câmera (tipo COLMAP, instalar só com aval).
- 30/11: doug autorizou e os 10 vídeos dos robôs foram baixados (yt-dlp do Baixador V6, Full HD, 1,4 GB) em E:\PROJETOS\SCAN3D\VIDEOS_ROBOS (somente leitura; LEIA-ME.md + LINKS.txt). Folhas de quadros sendo feitas em VIDEOS_ROBOS\_folhas para achar os trechos em que o robô gira. Próximo: escanear EMO (tCXj2kBvvYI) e BMO (l5ggH-YhuAw) de verdade.
- 25/11 noite: contorno em fundo de textura: a falha era a TELA clara do BMO encostada na borda (não as pernas); 'fechar dentes' ligado (20 fotos de textura 98,1% -> 98,8%; estresse de contorno igual 38/40); 'segunda opinião sem caixa' desligada (baixou). Rastreio: teste novo mais duro (testes\teste_rastreio_textura_duro.py, textura + ruído/oclusão) = 19/40; borrão (15), segurar na oclusão (18) e limiar 0,5 (19) não subiram e ficaram desligados. Ataques 67/67; teste antigo 2,9 px.
- 25/11: retomada (Claude). Testadas e DESLIGADAS por baixar a banca de críticos: escultura por campo contínuo (0,59→0,54) e escala pela caixa envolvente (0,59→0,47); ambas no espaço do laço. Ataques 67/67. Autoavaliação em Downloads\Feedbacks\08 (FEEDBACK DO CLAUDE - SCAN3D (25.11).md) + 4 atalhos. Seção própria do SCAN3D acrescentada no documento de domingo (backup E:\BACKUPS_CLAUDE\LISTA_DOMINGO_antes_scan3d_25nov.docx).
- 22/11: caminhos das fichas do executor atualizados para `E:\PROJETOS\...` depois da reorganização do E: de 21/11.
- 21/11: levantamento da lista de domingo (`21NOV_levantamento_lista_domingo\HISTORICO_DESTA_CONVERSA.md`).

Quem mexer neste projeto: acrescente uma linha no histórico acima (data + o que fez + onde ficou).

### INTERFACE.md — registro legado

# SCAN3D — interface para outros programas (ROBOFICINA, OTA, Ocrota)

*Escrito pelo Claude em 17/11/2026. Infraestrutura (não é aprendizado do Nerael).*

Python: `%USERPROFILE%\Downloads\ARCH-NEURAL 3D-MNLS v3\.venv\Scripts\python.exe` (já tem numpy, OpenCV 5, scipy, scikit-image; nada novo instalado).

```python
import sys
sys.path.insert(0, r"E:\PROJETOS NERAEL\34 - SCAN3D – visão, rastreio e modelagem 3D\PROGRAMA")
import scan3d
from scan3d import modelagem as M
```

## Motor de modelagem (pronto)
Unidades em **mm**. Eixos: X direita, **Y para cima**, Z para a frente (quem olha o robô de frente). Mesma convenção do three.js.

```python
receita = {"nome": "emo_cabeca", "passos": [
  {"forma": "caixa", "centro": [0, 60, 0], "tamanho": [95, 80, 67], "raio_canto": 12},          # op padrão = juntar
  {"forma": "toro", "centro": [0, 95, 0], "raio_maior": 45, "raio_menor": 5, "rot": [90, 0, 0]}, # arco do fone
  {"forma": "caixa", "centro": [0, 60, 33], "tamanho": [70, 45, 4], "raio_canto": 6, "op": "cortar"}, # vão da tela
  {"forma": "inflar", "png": "silhueta.png", "largura": 90, "profundidade": 40, "centro": [0,0,0], "perfil": 0.5},
  {"forma": "extrudar", "dxf": "perfil.dxf", "largura": 60, "profundidade": 5, "plano": "frente"},
  {"oco": 2.0},              # deixa oco com parede de 2 mm (para imprimir)
  {"espelhar": "x"}          # força simetria esquerda/direita
]}
malha, grade = M.construir(receita, res=160)   # res até 256; ~1-3 s em 128-160
print(malha.resumo())                          # vertices, triangulos, area, volume, tamanho_mm, fechada (True = imprime)
M.exportar_tudo(malha, r"E:\pasta", "emo_cabeca")   # .stl .obj (cor por vértice + grupos) .ply .dxf (3DFACE R12) .visor.json
```

- Formas: `esfera` (raio, escala), `caixa` (tamanho, raio_canto), `cilindro` (raio, altura, raio_canto; em pé no Y, `rot` para deitar), `capsula` (a, b, raio), `toro` (raio_maior, raio_menor), `cone` (raio_base, raio_topo, altura), `torno` (perfil [[raio, altura], ...] girado no Y), `extrudar` e `inflar` (de `png` preto-no-branco ou com transparência, `dxf` 2D, ou `mascara` numpy).
- Operações: `juntar` (padrão), `cortar`, `intersecao`, `juntar_suave` (+ `suave` em mm). Todas as formas aceitam `rot` [rx, ry, rz] em graus.
- Malha sempre fechada (campo de distância + cubos marchantes): `malha.fechada()`.
- Ler: `M.ler_stl(caminho)`, `M.ler_dxf_2d(caminho)` (LINE, LWPOLYLINE, POLYLINE, CIRCLE, ARC), `M.salvar_dxf_2d(caminho, poligonos)`.
- `*.visor.json`: posicoes (float32 base64), indices (uint32 base64), cores (uint8), rotulos (uint16) → `BufferGeometry` no three.js.

## Visão
- `scan3d.contorno.segmentar(img, caixa=[x,y,w,h], ponto=(x,y))` → `mascara`, `contorno`, `nos`, `caixa`, `confianca`, `camadas` (grupos de cor: casca, tela, olhos...). Fundo limpo: sozinho. Fundo bagunçado: precisa de caixa ou clique.
- `scan3d.rastreio.rastrear(video_ou_pasta_ou_lista, caixa=[x,y,w,h], com_mascara_a_cada=N)` → por quadro: caixa, centro, escala, angulo, confianca, perdido. `mapa_calor(video)` = onde mexe.
- `scan3d.linhas.segmentos(img)`, `pontos_de_fuga(img)` (3 eixos + foco), `elipses(img, mascara)` (rodas, olhos, arco do fone; com inclinação), `eixo_de_simetria(mascara)`, `quinas(malha)` + `salvar_dxf_linhas`.


## Ficha do robô → peças + fidelidade (combinado com a ROBOFICINA, 17/11)
CLI:
```
"%USERPROFILE%\Downloads\ARCH-NEURAL 3D-MNLS v3\.venv\Scripts\python.exe" -X utf8 -m scan3d.ficha <ficha.json> <pasta_saida> [--res 128] [--buscar-angulo 10]
```
(rodar com a pasta de trabalho em `...\34 - SCAN3D...\PROGRAMA`). Em Python: `scan3d.ficha.processar(ficha_ou_caminho, pasta_saida, res_padrao=128)` devolve o resumo.

Formato da ficha (exemplo pronto: `PROGRAMA\testes\fichas\emo_teste.json`):
```json
{"robo": "emo", "nome": "EMO Go Home",
 "pecas": [{"nome": "cabeca", "camada": "casca", "cor": "#2b2d33", "pai": "corpo",
            "junta": {"tipo": "giro", "eixo": [0,1,0], "origem": [0,55,0], "min": -90, "max": 90},
            "passos": [ ...receita do motor... ], "imprimir": {"oco": 1.6}, "res": 160}],
 "vistas": [{"nome": "frente", "imagem": "E:/.../q_0111.jpg", "yaw": 0, "pitch": 8, "caixa": [x,y,w,h], "ponto": [x,y], "buscar_angulo": 10}]}
```
- `imprimir`: `{"oco": mm}` = STL oco com parede; `true` = maciço; `false` = sem STL. `junta`, `pai`, `camada` são repassados (GLB `extras` e visor.json).
- yaw: 0 = de frente; 90 = câmera do lado +X (à direita de quem olha de frente). pitch positivo = câmera mais alta.
- Saída: `<peca>.obj/.stl/.visor.json`, `<robo>.glb` (um nó por peça, com nome, cor e extras), `<robo>_montado.obj/.stl`,
  `preview_*.png` (4 ângulos), `vista_<nome>_sobreposicao.png` (foto | verde = faltou na réplica, vermelho = sobrou),
  `vista_<nome>_replica.png`, `fidelidade.json` (nota_pct = IoU da silhueta, distancia_contorno_pct, faltou/sobrou, yaw/pitch achados), `resumo.json`.
- Tempo: ficha de teste com 6 peças em res 112 = 19 s.


## Reconstrução de 1 ou mais fotos (com espelho) — pronto
```python
from scan3d import reconstrucao as RC
malha, rel, recortes = RC.de_fotos([{"imagem": "frente.png", "yaw": 0, "pitch": 10},
                                    {"imagem": "lado.png", "yaw": 90, "pitch": 10, "yaw_aproximado": True}], altura_mm=118, res=128)
# ou com máscaras prontas: RC.reconstruir([RC.Vista(mascara, imagem, yaw, pitch)], altura_mm, res)
rel["evidencia"]   # % da superfície observado / inferido (espelho) / desconhecido
rel["medidas"]     # largura e profundidade com incerteza (mm); altura = escala informada
RC.malha_evidencia(malha)   # cópia pintada: verde observado, laranja inferido, vermelho desconhecido
```
Com 1 foto a profundidade é "inflada" (chute marcado como desconhecido). Com foto de frente + lado, ou vídeo girando, a forma fecha.

## Escanear por vídeo — pronto
```
python -X utf8 -m scan3d.escanear <video.mp4|pasta_de_quadros> <saida> --altura-mm 118 --caixa x,y,w,h [--volta-graus 360] [--chaves 14] [--res 128]
```
Rastreia, recorta, acha a volta (aparência + silhueta), acha a frente (silhueta mais simétrica), reconstrói com espelho, separa camadas de cor,
exporta STL/OBJ/PLY/DXF/visor.json + `escaneado_quinas.dxf` + `contrato_geometria.json` (medidas, incerteza, evidência, quadros usados, sha256).

## Blender 2.93 por dentro — pronto
```python
from scan3d import blender as B
r = B.rodar("modelo.ply", pasta, "nome", [{"tipo":"remesh","voxel_mm":1.2},{"tipo":"suavizar","voltas":8},{"tipo":"reduzir","fracao":0.4},{"tipo":"espessura","mm":2}],
            exportar=["stl","glb","fbx","dxf"], render_yaws=[0,40,90])
r["impressao"]  # arestas não-manifold, buracos, volume, imprime True/False (como a caixa 3D Print)
```
Cycles na placa de vídeo (CUDA) se houver, senão no processador (`SCAN3D_GPU=0` força o processador). A cor volta depois do remesh.

## Galeria de aval do CIS
`scan3d.galeria.publicar(id, titulo, foto, malha, frases, {rótulo: arquivo}, malha_evidencia)` cria `E:\CIS_TESTE_DESAFIOS\saidas\_robos3d\<id>\`
e põe o item na lista do aval (o `aval_cis.montar` também lê essas pastas). O aval do doug volta para o grafo com `scan3d.aprendizado.aprender_do_aval()`.

## Laço de críticos (motor do VID&A)
`PROGRAMAerramentas\laco_scan3d.py --ciclos N`: 21 críticos, 5 robôs de gabarito; ficha `FORJA\EXECUTOR_SEM_CLAUDE\FILA\scan3d_laco_criticos.json`.
Parâmetros que sobem a nota vão para `PROGRAMA\DADOS\parametros_aprendidos.json` (lidos pela reconstrução). Parar: `PROGRAMA\DADOS\laco\PARAR.txt`.


## Janela (18/11)
`INICIAR_SCAN3D.bat` (ou atalho SCAN3D na Área de Trabalho) → http://127.0.0.1:8841. Rotas: POST /api/modelar {passos, res}, /api/foto {imagem (data URL), caixa, ponto, yaw, pitch, altura_mm, extras:[...]}, /api/linhas {imagem}, /api/video {caminho, altura_mm, caixa, volta_graus} → GET /api/tarefa?id=.
Opções novas da reconstrução: `Vista(..., foco_px=...)` (perspectiva; desligada por padrão) e `reconstruir(..., camera_unica=True)` (vídeo: uma escala e um eixo para todos os quadros; o escanear usa), `fechar_costas=True` (hipótese; desligado por padrão).

## Modelar estilo Blender + Impressora (01/12)
Rotas novas do servidor (porta 8841, JSON):
- `POST /api/blender {op, ...}`: operações do Modelar (lista branca `OPS_BLENDER` em app/servidor.py: novo, posicoes, transformar_peca, extrudar, inset, bevel, loop_cut, subdividir, cortar_plano, espelhar, spin, ponte, preencher, mesclar, apagar, suavizar, normais, triangular, duplicar, separar, juntar, modificador {tipo, params}, impressao, desfazer, refazer, peca {acao}, todas). Resposta: `cena` (peças, camadas, desfazer) e `malha` (base64). Números fora do possível e operações que passariam de 1,5 milhão de faces são recusados antes de rodar.
- `POST /api/blender_importar {nome, extensao stl|obj|ply|glb, dados base64}` ou `{de_saida: "/saida/..."}` (último resultado do Foto/Vídeo).
- `POST /api/enviar_impressora {formato 3mf|stl|obj|ply|glb, pecas[], nome}` → arquivo em `E:\PROJETOS\SCAN3D\PARA_IMPRESSORA` + conferência (fechada ou não).
- `POST /api/fatiar {pecas[], ajustes{...}, nome}` → G-code em PARA_IMPRESSORA + resumo (camadas, filamento, gramas, tempo) + prévia.
Pela biblioteca: `from scan3d import blender_vivo as BV; BV.pedir({"op": "novo", "forma": "cubo", "tamanho": 20})` e `from scan3d import fatiador as FT; FT.fatiar(pecas, ajustes)`.

## Escanear: fotos e/ou vídeo → objeto 3D (06/12)
*Escrito pelo Claude em 06/12/2026 (pedido do doug de 02/12). Infraestrutura, fora do Nerael.*
- `POST /api/escanear {fotos:[{nome, dados base64}] | caminhos:[arquivo ou pasta], videos:[{caminho, ini_s, fim_s}], medidas:{altura_mm, largura_mm, profundidade_mm} (0,5 a 5000; vazio = no chute), retificar: true|false, sessao: id (para ACRESCENTAR fotos e refazer), res}` → `{tarefa}`; `GET /api/tarefa?id=` devolve `modelo` (visor), `evidencia`, `nuvem` (até 6000 pontos), `relatorio`, `arquivos` (STL/OBJ/PLY/GLB em /saida/app/escaneamentos/<sessao>/), `rodada`, `n_fotos`, `n_videos`.
- Motor: `scan3d/fotogrametria.py` (pontos RootSIFT → câmeras PnP + ajuste de feixes → escultura por silhueta em perspectiva → malha → escala pelas medidas → `scan3d/retificar.py` (faces retas voltam a ser retas)). Se as fotos não casam e há vídeo, cai no motor antigo `scan3d/escanear.py`.
- Chaves do motor (no módulo, o laço professor/aluno mexe): `TOLERA`, `FOLGA_PX`, `SIGMA`, `SUAVIZAR`, `FECHAR_BURACOS`, `RAIOS_LIVRES` (desligado), `RETIFICAR`.
- Aba **🖐️ Puxar (fácil)** (`app/web/puxar.js`): pincéis puxar/empurrar/alisar/achatar/arrastar/inflar com espelho; manda para Preparar por `/api/blender_importar`.
- **Laço professor/aluno** (`ferramentas/laco_professor_aluno.py`): professor = arquivo certo renderizado no Blender (`ferramentas/gabarito_professor_blender.py` → `DADOS/professor_bmo/<caso>/fotos + cameras.json + verdade.stl`); aluno = o motor; nota = % da superfície visível dentro de max(1 mm, 1% da altura), por lado (frente, costas, topo…), ondulação das faces retas e o teto que a silhueta alcança (`casca_ideal.stl`). Estado em `DADOS/laco_professor/estado.json`; `PARAR.txt` para.

### MANUAL_SCAN3D.md — registro legado

# Manual do SCAN3D / Impressora 3D

*Escrito pelo Claude em 01/12/2026. Abra o programa pelo atalho **SCAN3D** na Área de Trabalho (ou `E:\PROJETOS\SCAN3D\INICIAR_SCAN3D.bat`). Em cada aba, o botão **❓ Tour desta aba** mostra balões apontando cada controle.*

## O caminho de sempre
1. **Escanear o objeto de verdade** (aba *📷 Escanear*, a principal) ou fazer a peça do zero (*Modelar (estilo Blender)*, *Formas rápidas*).
2. **Acertar a malha**: aba *Modelar (estilo Blender)*.
3. **Enviar para a impressora**: botão 🖨️ no painel da direita do Modelar (grava 3MF, STL, OBJ ou PLY em `E:\PROJETOS\SCAN3D\PARA_IMPRESSORA`).
4. **Preparar e fatiar**: aba *Preparar e imprimir* → *Fatiar* → o G-code sai na mesma pasta.

## Modelar (estilo Blender)
O Blender 2.93 trabalha por trás, sem janela: as ferramentas são as dele.

| O quê | Como |
|---|---|
| Adicionar peça | painel da esquerda: forma + tamanho (mm) + **+**. Ou *Abrir arquivo…* (STL, OBJ, PLY, GLB) ou *Trazer o último escaneado* |
| Modo Objeto / Edição | barra de cima, ou a tecla **Tab** |
| Selecionar | clique (Shift soma ou tira) · **A** tudo/nada · **B** caixa · **1/2/3** vértice/aresta/face |
| Mover, girar, escalar | **G**, **R**, **S** · depois **X/Y/Z** trava o eixo · digite um número para a medida exata · **Enter** ou clique confirma · **Esc** ou botão direito cancela |
| Edição proporcional | **O** liga e desliga · roda do mouse durante o G/R/S muda o raio |
| Extrudar | **E** (ou o botão): puxa a seleção e você arrasta na direção da face |
| Inset | **I**: face para dentro (espessura e profundidade) |
| Chanfro / arredondar | **Ctrl+B**: largura, segmentos, perfil |
| Corte em laço | **Ctrl+R** com uma aresta selecionada: cortes |
| Subdividir | cortes e suavizar |
| Faca / cortar com plano | eixo, posição, e se só corta, tira um lado ou separa em 2 peças |
| Espelhar | eixo X, Y ou Z |
| Girar em volta (spin / torno) | eixo, ângulo, passos |
| Ponte, Preencher (**F**), Mesclar (**M**), Apagar (**X**), Dissolver, Suavizar, Duplicar (**Shift+D**), Separar (**P**), Juntar (**Ctrl+J**), Normais, Triangular | botões do painel |
| Seguir um traçado | *Desenhar traçado*, clique no chão para pôr os pontos, depois o modificador **seguir traçado** |
| Modificadores | subdivisão, espessura, matriz, espelho, chanfro, booleano (cortar/juntar/interseção com outra peça), remesh, reduzir, dobrar/torcer/afunilar/esticar, seguir traçado, parafuso, suavizar, suavizar corretivo, esferizar, onda, triangular, soldar, deslocar, casca de arame, separar bordas |
| Peças e camadas | painel da direita: clique ativa, clique duplo renomeia, 👁 esconde, campo *Camada* agrupa (Casca, Tela, Pernas...) |
| Ver tudo | **Home** enquadra todas as peças · roda do mouse aproxima · arrastar gira a vista (clique sem arrastar seleciona) |
| Desfazer / Refazer | **Ctrl+Z** / **Ctrl+Shift+Z** (40 passos) |
| Conferir | diz se a peça está fechada (sem buraco nem aresta solta) |

## Preparar e imprimir
| O quê | Como |
|---|---|
| Mesa | tamanho X, Y e altura da sua impressora |
| Peças | marque quais vão para a mesa; *Recarregar do Modelar* pega mudanças |
| Cortar e separar | cortar numa altura (vira 2 peças) · separar pedaços soltos · deitar 90° · escala % |
| Camadas e paredes | altura da camada, primeira camada, largura da linha, paredes, camadas de topo e base |
| Estrutura interna | densidade (%) e padrão: giroide, grade, linhas, triângulos, colmeia, concêntrico |
| Suportes e aderência | suportes automáticos (ângulo, densidade, folga), saia, aba (brim) |
| Material e velocidade | temperaturas, velocidades, diâmetro do filamento |
| Fatiar | gera o G-code e diz camadas, filamento (m e g) e tempo estimado; a régua mostra camada por camada |

**Limites do fatiador (honesto):** é um fatiador básico próprio. Não tem suporte em árvore, costura escondida, aceleração/avanço de pressão, várias cores nem perfil de cada impressora do mercado. Para peça importante, confira a prévia ou abra o 3MF no PrusaSlicer/OrcaSlicer/Cura.

## 📷 Escanear (a aba principal, 06/12)
Transforma **fotos, vídeos ou os dois** de um objeto de verdade num 3D fechado, pronto para imprimir.
1. **Fotos**: escolha várias de uma vez (dê a volta no objeto; de cima também ajuda). **Vídeo ou pasta**: cole o caminho, um por linha.
2. **Medidas** (opcional): altura, largura ou profundidade, medida com régua ou no chute. É o que dá o tamanho certo; com mais de uma, ele usa a do meio e mostra a diferença entre elas. Sem nenhuma, supõe 100 mm de altura e avisa.
3. **Deixar retas as faces retas**: endireita caixas, tampas e telas que a escultura deixa onduladas (curvas ficam como estão).
4. **Escanear**: ele acha de onde cada foto foi tirada (fotogrametria própria), esculpe o objeto pelas silhuetas e mostra o 3D. Verde = visto pelas fotos; vermelho = nenhuma foto viu.
5. **➕ Acrescentar e escanear de novo**: mande mais fotos ou vídeos; ele junta com os de antes e refaz **mais fino** (cada vista a mais aperta a forma e sobe a resolução).
6. **Abrir no Modelar** (para puxar ou consertar) ou **🖨️ Preparar e imprimir**.

**Funciona melhor** com objeto parado, fundo liso e diferente do objeto, boa luz e 20 a 40 fotos. **Objeto liso ou brilhante** (sem desenho) não deixa as fotos casarem: use um vídeo girando (ele cai sozinho no motor de vídeo) ou ponha marcas (fita crepe, adesivos). Buracos e cavidades (o vão de uma alça, o fundo de uma tela funda) a escultura por silhuetas não alcança.

## 🖐️ Puxar (fácil)
Massinha para o objeto escaneado, no jeito do XODÓ: **Trazer o último escaneado** (ou abrir um STL), escolher a mãozinha e passar com o **botão esquerdo**. Botão direito gira a vista, rodinha aproxima.
- **Puxar / Empurrar**: para fora ou para dentro. **Alisar**: tira caroço. **Deixar reto**: achata a parte tocada (bom para a tela e os lados do BMO). **Arrastar**: leva um pedaço junto com o mouse. **Inflar**: engorda a parte tocada.
- **Tamanho da mão** e **força**; **espelho** mexe os dois lados igual. **Desfazer** guarda 30 passos. **Pronto! Preparar e imprimir** leva direto para a impressora.

### As outras abas de escanear
- **Foto → 3D**: foto + caixa ou clique (fundo bagunçado) + ângulo e altura real. O que a foto não mostra é chute e aparece em vermelho no modo *Evidência*.
- **Vídeo → 3D**: vídeo do objeto **parado num prato que gira** (ou você andando em volta com o celular à mesma distância). Robô andando ou câmera solta não serve.
- **Linhas e eixos**: retas, os 3 eixos da foto, círculos (rodas, olhos) e o eixo de espelho.

## Onde ficam as coisas
- Programa: `E:\PROJETOS\SCAN3D\PROGRAMA` · arquivos para a impressora: `E:\PROJETOS\SCAN3D\PARA_IMPRESSORA` · resultados das abas: `PROGRAMA\SAIDA\app`.
- Aprendizado (grafo GEP, regras, fórmulas e receitas): `E:\NERAEL_GEP\scan3d.gep.sqlite`.

### INDICE_ORIGINAL.md — registro legado

# SCAN3D — visão e modelagem 3D — material de base

Pasta do programa: `E:\PROJETOS NERAEL\34 - SCAN3D – visão, rastreio e modelagem 3D`

Regras: só licença livre; copyleft (GPL, AGPL, LGPL, MPL) só como referência ou mantendo a mesma licença; antes de baixar, conferir vírus;
nenhum modelo de IA baixado entra no programa; o que for baixado fica nesta pasta, no E:.

## 1. Já pesquisado antes (links das pesquisas no E:)

Nenhuma pesquisa anterior com links nesta pasta.

## 2. Projetos no GitHub com licença livre (mais estrelas primeiro)

Triagem automática pela busca do GitHub: alguns podem não ter nada a ver com o programa; conferir antes de usar.

| Projeto | Licença | Estrelas | Última mudança | O que é | Achado pela busca |
|---|---|---|---|---|---|
| [nerfstudio-project/nerfstudio](https://github.com/nerfstudio-project/nerfstudio) | Apache-2.0 | 12.224 | 2025-07-29 | A collaboration friendly studio for NeRFs | photogrammetry |
| [OpenDroneMap/ODM](https://github.com/OpenDroneMap/ODM) | AGPL-3.0 (copyleft) | 6.605 | 2026-11-13 | A command line toolkit to generate maps, point clouds, 3D models and DEMs from drone, balloon or kite images. 📷 | photogrammetry |
| [openMVG/openMVG](https://github.com/openMVG/openMVG) | MPL-2.0 (copyleft) | 6.603 | 2026-11-07 | open Multiple View Geometry library. Basis for 3D computer vision and Structure from Motion. | photogrammetry |
| [WebODM/WebODM](https://github.com/WebODM/WebODM) | AGPL-3.0 (copyleft) | 4.280 | 2026-11-17 | User-friendly, commercial-grade software for processing aerial imagery. ✈️ Download it for free! | photogrammetry |
| [SBCV/Blender-Addon-Photogrammetry-Importer](https://github.com/SBCV/Blender-Addon-Photogrammetry-Importer) | MIT | 1.382 | 2026-02-16 | Addon to import different photogrammetry formats into Blender | photogrammetry |
| [LeonLok/Multi-Camera-Live-Object-Tracking](https://github.com/LeonLok/Multi-Camera-Live-Object-Tracking) | GPL-3.0 (copyleft) | 1.121 | 2021-12-19 | Multi-camera live traffic and object counting with YOLO v4, Deep SORT, and Flask. | object tracking opencv |
| [pageauc/speed-camera](https://github.com/pageauc/speed-camera) | Apache-2.0 | 1.113 | 2026-09-23 | A Unix, Windows, Raspberry Pi Object Speed Camera using python3, opencv, video streaming, motion tracking.  Includes a Standalone Web Server , Image Search usin | object tracking opencv |
| [DmitryRyumin/ICCV-2023-25-Papers](https://github.com/DmitryRyumin/ICCV-2023-25-Papers) | MIT | 973 | 2025-11-07 | ICCV 2023-2025 Papers: Discover cutting-edge research from ICCV 2023-25, the leading computer vision conference. Stay updated on the latest in computer vision a | photogrammetry |
| [dfki-ric/phobos](https://github.com/dfki-ric/phobos) | BSD-3-Clause | 915 | 2026-07-14 | An add-on for Blender allowing to create URDF, SDF and SMURF robot models in a WYSIWYG environment. | sdf modeling |
| [Lewis-Stuart-11/3DGS-to-PC](https://github.com/Lewis-Stuart-11/3DGS-to-PC) | Apache-2.0 | 824 | 2025-11-02 | 3DGS-to-PC: 3D Gaussian Splatting to Dense Point Clouds [3D-VAST: ICCVW 2025] | photogrammetry |
| [adipandas/multi-object-tracker](https://github.com/adipandas/multi-object-tracker) | MIT | 698 | 2026-07-17 | Multi-object trackers in Python | object tracking opencv |
| [ethz-asl/polygon_coverage_planning](https://github.com/ethz-asl/polygon_coverage_planning) | GPL-3.0 (copyleft) | 671 | 2023-11-13 | Coverage planning in general polygons with holes. | photogrammetry |
| [RizwanMunawar/yolov7-object-tracking](https://github.com/RizwanMunawar/yolov7-object-tracking) | AGPL-3.0 (copyleft) | 653 | 2026-11-05 | YOLOv7 Object Tracking Using PyTorch, OpenCV and Sort Tracking | object tracking opencv |
| [srianant/kalman_filter_multi_object_tracking](https://github.com/srianant/kalman_filter_multi_object_tracking) | MIT | 563 | 2023-06-02 | Multiple object tracking using Kalman Filter and Hungarian Algorithm - OpenCV | object tracking opencv |
| [RizwanMunawar/yolov8-object-tracking](https://github.com/RizwanMunawar/yolov8-object-tracking) | AGPL-3.0 (copyleft) | 377 | 2026-01-13 | YOLOv8 Object Tracking Using PyTorch, OpenCV and Ultralytics | object tracking opencv |
| [bikz05/object-tracker](https://github.com/bikz05/object-tracker) | MIT | 341 | 2019-07-29 | Object Tracker written in Python using dlib and OpenCV | object tracking opencv |
| [automaticdai/rpi-object-detection](https://github.com/automaticdai/rpi-object-detection) | MIT | 317 | 2026-11-06 | Real-time object detection and tracking with Raspberry Pi and OpenCV! | object tracking opencv |
| [princeton-computational-imaging/Diffusion-SDF](https://github.com/princeton-computational-imaging/Diffusion-SDF) | MIT | 281 | 2023-07-28 | Official code repository for the paper: “Diffusion-SDF: Conditional Generative Modeling of Signed Distance Functions” | sdf modeling |
| [noshluk2/ROS2-Self-Driving-Car-AI-using-OpenCV](https://github.com/noshluk2/ROS2-Self-Driving-Car-AI-using-OpenCV) | MIT | 219 | 2024-07-10 | ROS2 Self Driving Car using Deeplearning and Object Tracking through openCV | object tracking opencv |
| [handcraftedcc/SDFModeler](https://github.com/handcraftedcc/SDFModeler) | GPL-3.0 (copyleft) | 128 | 2026-11-05 | SDF Modeling Toolset for Houdini | sdf modeling |
| [vivekhsridhar/tracktor](https://github.com/vivekhsridhar/tracktor) | MIT | 125 | 2022-09-15 | Python and OpenCV based object tracking software | object tracking opencv |
| [RizwanMunawar/yolov5-object-tracking](https://github.com/RizwanMunawar/yolov5-object-tracking) | AGPL-3.0 (copyleft) | 123 | 2025-10-21 | YOLOv5 Object Tracking + Detection + Object Blurring + Streamlit Dashboard Using OpenCV, PyTorch and Streamlit | object tracking opencv |
| [FastTrackOrg/FastTrack](https://github.com/FastTrackOrg/FastTrack) | GPL-3.0 (copyleft) | 123 | 2026-08-13 | FastTrack is a cross-platform application designed to track multiple objects in video recording. | object tracking opencv |
| [markusmoenig/SignedLua](https://github.com/markusmoenig/SignedLua) | GPL-3.0 (copyleft) | 108 | 2022-08-02 | Signed is a 3D modeling and construction language based on Lua and SDFs. Signed will be available for macOS and iOS and is heavily optimized for Metal. | sdf modeling |
| [mkeeter/halfspace](https://github.com/mkeeter/halfspace) | MPL-2.0 (copyleft) | 83 | 2026-11-08 | An experimental IDE for solid modeling with distance fields | sdf modeling |

## 3. Outros sites (buscas prontas)

- arXiv — "single view 3d reconstruction": https://arxiv.org/search/?searchtype=all&query=single%20view%203d%20reconstruction
- Papers with Code — "single view 3d reconstruction": https://paperswithcode.com/search?q_meta=&q=single%20view%203d%20reconstruction
- Printables — "photogrammetry": https://www.printables.com/search/models?q=photogrammetry
- Thingiverse — "photogrammetry": https://www.thingiverse.com/search?q=photogrammetry
- Hackaday.io — "photogrammetry": https://hackaday.io/search?term=photogrammetry
- Instructables — "photogrammetry": https://www.instructables.com/search/?q=photogrammetry

## 4. Baixado de verdade (17/11, zip do GitHub, sem executar nada)

6 repositórios baixados (126.8 MB). Antivírus: **não rodou** (o Windows Defender está desligado neste PC e o comando pede administrador). Rode o seu antivírus nesta pasta antes de executar qualquer coisa.

| Repositório | Licença | Situação | Pasta |
|---|---|---|---|
| [LeonLok/Multi-Camera-Live-Object-Tracking](https://github.com/LeonLok/Multi-Camera-Live-Object-Tracking) | GPL-3.0 | baixado (97.3 MB) | E:\PROJETOS NERAEL\34 - SCAN3D – visão, rastreio e modelagem 3D\MATERIAL_BASE\github\LeonLok__Multi-Camera-Live-Object-Tracking |
| [RizwanMunawar/yolov7-object-tracking](https://github.com/RizwanMunawar/yolov7-object-tracking) | AGPL-3.0 | baixado (0.1 MB) | E:\PROJETOS NERAEL\34 - SCAN3D – visão, rastreio e modelagem 3D\MATERIAL_BASE\github\RizwanMunawar__yolov7-object-tracking |
| [SBCV/Blender-Addon-Photogrammetry-Importer](https://github.com/SBCV/Blender-Addon-Photogrammetry-Importer) | MIT | baixado (22.3 MB) | E:\PROJETOS NERAEL\34 - SCAN3D – visão, rastreio e modelagem 3D\MATERIAL_BASE\github\SBCV__Blender-Addon-Photogrammetry-Importer |
| [dfki-ric/phobos](https://github.com/dfki-ric/phobos) | BSD-3-Clause | baixado (3.0 MB) | E:\PROJETOS NERAEL\34 - SCAN3D – visão, rastreio e modelagem 3D\MATERIAL_BASE\github\dfki-ric__phobos |
| [pageauc/speed-camera](https://github.com/pageauc/speed-camera) | Apache-2.0 | baixado (3.4 MB) | E:\PROJETOS NERAEL\34 - SCAN3D – visão, rastreio e modelagem 3D\MATERIAL_BASE\github\pageauc__speed-camera |
| [srianant/kalman_filter_multi_object_tracking](https://github.com/srianant/kalman_filter_multi_object_tracking) | MIT | baixado (0.7 MB) | E:\PROJETOS NERAEL\34 - SCAN3D – visão, rastreio e modelagem 3D\MATERIAL_BASE\github\srianant__kalman_filter_multi_object_tracking |

### TESTES_LOTE06.txt — registro legado

test_corrupcao (testes.teste_checkpoints.CheckpointTest.test_corrupcao) ... ok
test_invalidacao (testes.teste_checkpoints.CheckpointTest.test_invalidacao) ... ok
test_limite (testes.teste_checkpoints.CheckpointTest.test_limite) ... ok
test_reutilizar_e_acrescentar (testes.teste_checkpoints.CheckpointTest.test_reutilizar_e_acrescentar) ... ok
test_sem_diretorio (testes.teste_checkpoints.CheckpointTest.test_sem_diretorio) ... ok
test_historico (testes.teste_calibracao_integrada.CalibracaoTest.test_historico) ... ok
test_meta_completa (testes.teste_calibracao_integrada.CalibracaoTest.test_meta_completa) ... ok
test_meta_incompleta (testes.teste_calibracao_integrada.CalibracaoTest.test_meta_incompleta) ... ok
test_meta_invalida (testes.teste_calibracao_integrada.CalibracaoTest.test_meta_invalida) ... ok
test_meta_sem_caso (testes.teste_calibracao_integrada.CalibracaoTest.test_meta_sem_caso) ... ok
test_regressao (testes.teste_calibracao_integrada.CalibracaoTest.test_regressao) ... ok
test_arquivos_presentes (testes.teste_inicializacao.InicializacaoTest.test_arquivos_presentes) ... ok
test_ausentes (testes.teste_inicializacao.InicializacaoTest.test_ausentes) ... ok
test_dependencias_ausentes (testes.teste_inicializacao.InicializacaoTest.test_dependencias_ausentes) ... ok
test_concorrencia (testes.teste_sessao.SessaoTest.test_concorrencia) ... ok
test_host_origem (testes.teste_sessao.SessaoTest.test_host_origem) ... ok
test_identificadores (testes.teste_sessao.SessaoTest.test_identificadores) ... ok
test_json_atomico (testes.teste_sessao.SessaoTest.test_json_atomico) ... ok
test_reserva (testes.teste_sessao.SessaoTest.test_reserva) ... ok
test_erro_e_liberacao (testes.teste_fila.FilaTest.test_erro_e_liberacao) ... ok
test_interrupcao (testes.teste_fila.FilaTest.test_interrupcao) ... ok
test_log_limitado (testes.teste_fila.FilaTest.test_log_limitado) ... ok
test_ordem_limite_e_persistencia (testes.teste_fila.FilaTest.test_ordem_limite_e_persistencia) ... ok
test_resultado_invalido (testes.teste_fila.FilaTest.test_resultado_invalido) ... ok
test_politica_http (testes.teste_http_local_stub.HTTPTest.test_politica_http) ... ok
test_video_e_historico (testes.teste_http_fila_stub.HTTPFilaTest.test_video_e_historico) ... ok

----------------------------------------------------------------------
Ran 26 tests in 1.439s

OK

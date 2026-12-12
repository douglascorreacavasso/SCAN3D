# SCAN3D — recuperação incremental

Autor: Douglas Corrêa Cavasso. | 2026-12-12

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

# SCAN3D — recuperação incremental

Autor: Douglas Corrêa Cavasso. | 2026-12-12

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

# SCAN3D — recuperação incremental

Autor: Douglas Corrêa Cavasso. | 2026-12-12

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

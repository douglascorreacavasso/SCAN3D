# SCAN3D — recuperação incremental

Autor: Douglas Corrêa Cavasso. | 2026-12-12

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

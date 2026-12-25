# SCAN3D R5 — diagnóstico de sementes da fotogrametria (não homologado)

Continuação independente de [R4](https://github.com/douglascorreacavasso/SCAN3D/tree/a39fc58b8b83a014419e12750717312e59a15c8c/documentos/homologacao/fotogrametria-r4-seed). R3/R4 permanecem negativos no scanner automático. Esta rodada não os recalcula e não promove a alternativa de R4. Sem alteração de motor, aprendizagem ou limiares.

## Método

OpenCV 5.1.0, NumPy 2.3.5, SciPy 1.17.0 em Linux. A fonte nativa e quatro Git blobs exatos são verificados. Três objetos autorais renderizados por interseção analítica de raio com caixa/elipsoide e textura determinística, focal 576 px, imagens 640×640. As máscaras exatas do render são fornecidas ao estágio de pontos/pareamento (não se avalia segmentação). SIFT/RootSIFT, FLANN recíproco, F/MAGSAC, homografia, união de trilhas, matriz essencial, recoverPose e triangulação da própria implementação são executados. O rastreamento de linhas Python observa o estágio de rejeição sem substituir decisões. A checagem geométrica independente usa o raio subpixel na primeira vista e a projeção em segunda vista, distingue fora de objeto/oclusão. Até 3 px é consistência geométrica apenas; não equivale a identidade semântica, mudança de acurácia global ou medição física. Não se somam pares repetidos como pontos 3D únicos. 

Critérios fixados antes do primeiro ensaio em `criterios.md`; ensaio suplementar de canto, distinto e pré-descrito após o primeiro, em `criterios-canto.md`. Não houve necessidade de relaxar H>0,92, mínimo 25 cheirality, 30 trilhas, 4px e 2° parallax.

## Resultados

| Caso | Pares F aceitos/avaliados | F pares consistentes / visíveis (total F) | Trilhas | Início nativo |
|---|---:|---:|---:|---|
| 73501 caixa, fachada parcial, 7 fotos | 21/21 | 7070/7122 (7172) | 1159 | não; 12/12 sementes rejeitadas por H>0,92 |
| 73502 elipsoide, 7 fotos | 18/21 | 1367/1390 (1396) | 395 | par 2–3, 151/151 trilhas elegíveis |
| 73503 caixa, atravessa canto, 12 fotos | 37/66 | 11876/11936 (12003) | 2480 | par 6–7, 301/304 trilhas elegíveis |

- 73501: homografia nos 21 pares aceitos entre 0,9826 e 1; essencial, cheirality, DLT, reprojeção e parallax **não alcançados**. As correspondências F eram geometricamente consistentes em 7070/7122 visíveis (99,27%); 52 discrepantes, 48 sem interseção com a superfície de origem e 2 oclusas/fora. Logo, não se sustenta atribuir o bloqueio neste caso a falha de SIFT/quantidade de correspondências.
- 73502: primeira tentativa H=0,7347, 142/147 inliers no recoverPose e 151 trilhas trianguladas, sem rejeições nas 151 elegíveis. O número de trilhas pode exceder pares diretos devido a associação transitiva por outras vistas. Não se mede erro de pose/triangulação em mm neste diagnóstico.
- 73503 (nova cobertura): primeiras duas sementes H=0,9933 e 0,9965 recusadas; terceira H=0,7970, recoverPose 270/271 e 301/304 trilhas aceitas, três por reprojeção >4 px rejeitadas. Nenhuma rejeição por DLT inválido, profundidade negativa ou parallax nas 304 elegíveis.
- A soma por tentativa de rejeição de trilha foi conferida por assert independente no harness, quando atingida. Uma trilha fora das duas imagens não é falha geométrica.

A fachada tem evidência predominantemente planar, e a rejeição é uma proteção matemática deliberada. Os casos não planares ou com cobertura de canto demonstram que a porta de entrada pode funcionar sem relaxar regras. Não há causa única de defeito de código demonstrada nesta rodada; não é lícito concluir que R4 perdeu os casos antigos pela mesma causa sem instrumentá-los (não repetidos). Não há patch proposto. Próxima ação útil: incorporar feedback explícito de captura para evidência planar dominante e avaliar reconstrução final em novo corpus, mantendo abstinência sem suporte geométrico. A decisão não depende de recálculo destes resultados.

## Reproduzir (somente se necessário)

A partir do checkout do candidato, ambiente Python com versões acima e dependências do projeto:

```sh
PYTHONPATH=. python documentos/homologacao/fotogrametria-r5-diagnostico/diag.py --repo . --out /tmp/scan3d-r5-new
PYTHONPATH=. python documentos/homologacao/fotogrametria-r5-diagnostico/corner.py --repo . --out /tmp/scan3d-r5-corner-new
```

Os recibos brutos e três imagens exclusivamente autorais acompanham o ensaio. A execução suplementar usou comando equivalente ao arquivo corner.py (saída original preservada). Não houve scanner completo, bundle adjustment, registro PnP subsequente, malha, calibração física, GUI, EDIFICA ou instalação. A recuperação de uma semente não é reconstrução aprovada.

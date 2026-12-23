# SCAN3D × MOTRIZ — análise de geometria virtual candidata

Base SCAN3D 1c9461a9989ace3e2dffa04a52ce5e4f4ca860d8. API de Malha e render.silhueta originais intactos. Motor L2-15 Medidor 3D 0.1.0 (união raster NumPy) e L2-06 Réplica por ângulos 0.1.1 ([prova MOTRIZ](https://github.com/douglascorreacavasso/MOTRIZ-Fabrica-de-Motores/commit/d7124f75c4449c300b13ae09fa5cabd8fd46b92a)). Apenas imports relativos qualificados; fontes/fórmulas preservadas, hashes em source-manifest.json.

## Opções explícitas
No checkout candidato com Python, NumPy e OpenCV existentes:
- `python -B -m scan3d.revisao_virtual silhueta entrada.json` — chama render.silhueta nativo, ortográfica com auto-fit à caixa da referência.
- `python -B -m scan3d.revisao_virtual silhueta entrada.json --motriz` — adiciona pontuação da união raster CPU, sem substituir a anterior.
- `python -B -m scan3d.revisao_virtual casca entrada.json --motriz` — máscara virtual calibrada, casca voxel e conferência em Malha nativa. Sem flag, absteve. Não substitui reconstrução padrão/marching cubes.
Os JSONs de exemplo nesta pasta são gerados sinteticamente. A API correspondente é scan3d.revisao_virtual.silhueta/casca. Origem declarada "sintetica" obrigatória, sem fotos/dispositivo ou escala física. A silhueta tem auto-fit, não é registro de câmera com precisão métrica. Casca recebe calibração ortográfica explícita para centro de voxel em unidades virtuais; pode exagerar geometria escondida. Saída não é aprovação de fabricação. Sem arquivo de produção, câmera, aprendizado do usuário ou alteração de main.

## A/B independente
Nove casos de malhas fechadas extrudadas autorais (anel, cruz, escada), 3 seeds e 6 holdout. Máscaras verdadeiras pela inclusão analítica dos centros de pixels no perfil, câmera ortográfica frontal conhecida, 8 px/unidade, mesmo bbox de referência para os dois medidores. Volume analítico conferido no Malha nativo. A = render.silhueta OpenCV (fillPoly agrupado); B = união de triângulos raster NumPy real. Gate pré-fixado: ganho médio IoU >=0,10, IoU candidato >=0,85 e nenhuma queda individual >0,02.
- Holdout IoU médio A 0,316863; B 0,921784, ganho 0,604921. Ganho mínimo por caso 0,583333.
- Captura da máscara de anel mostra concretamente cancelamento par-ímpar das superfícies projetadas em conjunto, mitigado pela união. O candidato ainda tem pixels de borda divergentes, não IoU perfeita.
- Relatório padrão idêntico nos nove casos; volume e fechamento nativos preservados.

## Casca voxel independente
Nove conjuntos (anel vazado, níveis escalonados, sólidos separados), três vistas ortográficas calibradas de eixos cardinais, 3 px/unidade. Malha e volume/área analíticos pelo número de centros e faces expostas. 9/9 confirmados, 6 holdout. Exemplo anel: 120 unidades³, 288 unidades², arestas fechadas. Contraprova importante: cubo com cavidade interna completamente oculta, 316 voxels verdadeiros vs 343 visual hull (+27), não recuperável pelas silhuetas. Não certificar volume interno.
Cinco guardas (vistas repetidas, casca toca limite da grade, máscara não binária, falta de opt-in, origem não sintética) confirmados. CLI e API iguais em ambos os caminhos (silhueta e casca). Não foi comparado ao marching cubes: SciPy/scikit-image não estavam disponíveis no ambiente existente e não se instalou nada. Não é homologação de impressão, reconstrução real ou colisão.

Reprodução: `python -B prova_motriz_virtual.py PASTA_ABSOLUTA_VAZIA`. A prova gera máscaras, objetos, imagens e laudo, sem usar câmera, rede ou dados de produção. A evidência casca-virtual.png é render real da Malha de exemplo via render.imagem nativo.

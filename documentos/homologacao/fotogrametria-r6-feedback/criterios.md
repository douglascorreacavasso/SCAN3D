# Critérios pré-declarados — R6
Rodada independente; seeds 73600–73603. Mesmo motor nativo, OpenCV, máscaras autorais dadas; não se reexecuta R3–R5. O patch apenas registra motivos já existentes no controle de fluxo, mantém limiares, ordem e decisões.
1. Imagens uniformes: ambos recusam; candidata distingue sem pares com orientação de sobreposição/nitidez.
2. Caixa predominantemente frontal, 5 vistas novas: ambos recusam; só diagnosticar planaridade dominante se todas as sementes efetivamente avaliadas forem recusadas por H >0,92. Se a cena não produzir esta condição, registrar reprovação sem retune.
3. Elipsoide novo, 7 vistas: comparar a mesma lista de correspondências obtidas pelo motor nativo, com RNG reiniciado; ambos devem aceitar a mesma semente, poses e pontos exatamente iguais. Contadores totalizam tentativas.
4. Ablação controlada de trilhas no mesmo conjunto de pontos (não conta como nova foto nem valida acurácia): ambos recusam, contabilizar falta de triangulação, não atribuir causa única a planaridade.
5. Correspondências artificiais inconsistentes (não imagem) passadas diretamente à semente nativa: ambos recusam, contadores devem totalizar. Não exigir um estágio escolhido depois.
6. ValueError compatível e contagem válida, sem manter arquivo exportado, alteração de limiar ou promoção. Só aprovar feedback neste escopo, não reconstrução ou UI.

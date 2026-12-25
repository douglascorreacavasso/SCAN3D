# SCAN3D R6 — feedback de captura por motivo observado (candidato)

R5 (ab6ce2bd5fc243b2cc22b6e95747e6f2b5fa033a) demonstrou casos de degeneração planar; R6 não os recalcula. Modificação isolada em `fotogrametria.py`, a partir do blob nativo f4ce9da89f3a45c68d6f11425973360f7f50272e. O patch instrumenta os ramos de rejeição já existentes e muda apenas o diagnóstico, não a seleção, os limiares, a matemática, a decisão de aceitar/recusar ou a geometria calculada. O código instalado e o fonte produtivo do repositório não foram alterados.

## Interface nativa Python
`FalhaCaptura` continua sendo `ValueError`; mantém uma mensagem orientativa em português e atributos `codigo` e `diagnostico`. `achar_cameras` entrega `sem_pares` quando nenhum par casou; `planaridade_dominante` somente se **todos os pares iniciais avaliados** foram recusados por homografia alta; caso contrário, `geometria_inicial_insuficiente` com contadores de homografia, matriz essencial, pose e poucas trilhas. Não afirma que uma fachada inteira, ou todo corpus, seja planar. A orientação é captar também um canto/outra face, mover a câmera mantendo sobreposição, nitidez e detalhes. Não garante êxito. A classe `Cena` guarda `diagnostico_semente` e o relatório de sucesso passa a expor os mesmos contadores. Não foram simuladas exceções de OpenCV.

## Resultado
17/17 verificações pré-declaradas, OpenCV 5.1.0, NumPy 2.3.5, SciPy 1.17.0 Linux. Quatro blobs nativos conferidos.

- Imagens uniformes: ambos recusaram via `achar_cameras`, candidato `sem_pares`.
- Nova caixa frontal (5 fotos, seed 73601): ambos recusaram via `achar_cameras`; os 10/10 pares iniciais efetivamente avaliados tinham homografia acima do limite existente. Candidato `planaridade_dominante`, dica de canto/outra face.
- Novo elipsoide (7 fotos, seed 73602): 13 pares/320 trilhas; comparador e candidato selecionaram exatamente o par 3–4, 120 pontos; igualdade exata de poses e pontos numéricos. O teste isola a semente e usa as correspondências nativas obtidas uma vez.
- Ablação de trilhas desse conjunto: 12/12 tentativas recusadas por poucas trilhas, código geral; ambos os resultados iguais.
- Contraprova controlada de 64 correspondências inconsistentes (seed 73603, não fotos): uma rejeição por pose e decisão idêntica. Não alcançou rejeição por matriz essencial inválida; contador correspondente não homologado empiricamente.

Não se conclui nova acurácia, nem sucesso na reconstrução completa, GUI, calibração física, segmentação, PnP posterior, malha ou instalação. A exceção é entregue pela API/entrada nativa; exibição na aplicação ainda pendente. A integração experimental é apenas visível quando importada/aplicada em cópia, e não substitui versões anteriores.

## Reproduzir
No checkout deste candidato, com dependências pinadas no recibo:
```sh
PYTHONPATH=.:documentos/homologacao/fotogrametria-r5-diagnostico python documentos/homologacao/fotogrametria-r6-feedback/test.py . /tmp/scan3d-r6-new
```
O harness usa o renderizador autoral R5 sem os seeds R5, compara a fonte produtiva exata com a candidata em diretório separado e não exporta malha. Critérios pré-declarados e recibo bruto acompanham.

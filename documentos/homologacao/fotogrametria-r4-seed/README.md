# SCAN3D R4 — seleção de par inicial com apoio potencial de terceira vista

**Reprovado para melhoria do scanner automático.** Prova positiva limitada aos grafos com correspondências fornecidas. A correção experimental não foi aplicada ao produto. R3 e todas as falhas preservados.

Hipótese causal limitada: o método nativo Cena.iniciar pode favorecer um par grande não planar que serve para triangulação inicial mas não para registrar uma terceira câmera. O método registrar_proxima exige ≥12 observações de pontos 3D em imagem ainda não registrada. O diff prioriza, apenas entre os mesmos 12 melhores pares anteriores, os que possuem ≥12 trilhas potenciais compartilhadas com pelo menos uma terceira câmera. Prioridade estável, sem mudar os gates geométricos ou o limite de tentativas. Suporte potencial não garante inliers. Não foi demonstrado que seja a causa da falha R3; não corrige dimensões da malha.

## Resultado com quatro grafos novos (projeções OpenCV, correspondências dadas)

| Seed | Cenário | Câmeras baseline → candidata | Pontos baseline → candidata |
|---|---|---:|---:|
| 73101 | Par 0/1 isolado; outro componente viável | 2 → 3 | 141 → 70 |
| 73102 | Par 0/1 isolado; outro componente viável | 2 → 3 | 142 → 71 |
| 73103 | Todas as quatro conectadas | 4 → 4 | 220 → 220 |
| 73104 | Nenhum par com apoio para terceira | 2 → 2 | 140 → 140 |

**16/16** verificações do protocolo A. Nos dois casos de ilha, a semente candidata 1/3 registrou via PnP a câmera 2 com 70/71 inliers, sem registrar câmera 0. A redução de pontos explícita é uma troca, não ganho universal de reconstrução. Reprojeção mediana em píxeis entre 0,0000067 e 0,0000177 da candidata. Os controles mantiveram semente e dados; no caso sem apoio, abstenção preservada. O teste usa essencial, recoverPose, DLT, ajuste de feixes e PnP nativos; não prova o matcher a partir de fotos.

## Duas cenas autorais novas de fotos perspectiva (FG.escanear real)

| Seed | Vistas | RootSIFT mediana | Pares aceitos | Câmeras B→C |
|---|---:|---:|---:|---:|
| 73201 | 10 | 831 | 10 | 0→0 |
| 73202 | 12 | 793 | 13 | 0→0 |

Nos dois casos, em ambos os braços: ValueError de par inicial insuficiente. Sem completar pipeline, sem malha/exportação; sete métricas R3 pós-inicialização por caso e braço não alcançadas. As verificações B de ausência de regressão não indicam sucesso funcional quando os braços igualmente falham. Nenhum ganho B: **gate R4 reprovado**. Não é correção pronta; patch somente documental, não muda scan3d/fotogrametria.py. Evitar reaplicar ou retunar o caso; antes de outro teste, diagnóstico instrumental separado da rejeição de homografia, essential/recoverPose e contagem DLT em novos mundos — sem afirmar causa a partir do erro genérico.

## Reprodução isolada

Em checkout candidato que preserva R3, Python 3.12.16, OpenCV 5.1.0 (headless 5.1.0.95), NumPy 2.3.5, SciPy 1.17.0 e scikit-image 0.26.0:

```bash
R3=documentos/homologacao/fotogrametria-r3-native
R4=documentos/homologacao/fotogrametria-r4-seed
cp scan3d/fotogrametria.py /tmp/fotogrametria-r4.py
patch /tmp/fotogrametria-r4.py < "$R4/seed-priority.diff"
PYTHONPATH=. OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 python "$R4/benchmark.py" nova_pasta_inexistente --repo . --candidate /tmp/fotogrametria-r4.py --r3 "$R3/benchmark.py"
```

O teste confere SHA256 do candidato aplicado (19f7094a9b215dda8b5fa1f93b22072e22b2348272aeb02ec8fde066513ca068), 4 blobs originais e recibo registra hashes dos critérios, benchmark e auxiliar R3. Nenhuma repetição R3; auxiliar reutiliza só renderização/medição/funções de entrada, não suas seeds ou mundos. Duas PNGs autorais de novos mundos preservadas. Sem PC físico, UI, EDIFICA, treino, custo, dados privados, nem homologação métrica.

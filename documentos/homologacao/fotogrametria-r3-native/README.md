# SCAN3D R3 — fotogrametria perspectiva com verdade geométrica autoral

**Resultado: reprovado para reconstrução métrica / pipeline automático.** Nova prova nativa de OpenCV e malha, não repete o oráculo de ocupação R2. Fonte intacta, quatro blobs conferidos do commit `198ff37ce1dbb61be6d3e388688fcc5c551c5ac1`; `benchmark.py` e `criterios.md` congelados antes da primeira execução de imagens. Nenhuma otimização ou repetição para elevar a nota.

- Dois paralelepípedos distintos (96×64×48 e 74×103×57 mm); câmera perspectiva com 8 azimutes, elevações alternadas ±8°, textura aleatória fixa por face; imagens autorais rasterizadas por interseção analítica raio/caixa (sem fotografia real, nem Blender). Duas amostras PNG exatas ao lado.
- A: máscara, matrizes conhecidas e correspondências 2D geradas por **OpenCV projectPoints**; `Foto`, `Cena.triangular_trilhas`, `reconstruir` reais. É um teste de geometria com correspondências dadas, NÃO de calibração automática ou câmera física.
- B: `FG.escanear` real com oito imagens, caixa informada e altura (sem máscaras, poses ou correspondências dadas). Detecção RootSIFT, correspondência, inicialização de câmera e fluxo nativos. Uma tentativa.
- C: três imagens idênticas; abstinência e ausência de STL.

| Evidência | Caixa A | Caixa B | Limite prévio |
|---|---:|---:|---|
| Trilhas reconstruídas | 400/400 | 400/400 | ≥90% |
| Mediana erro 3D (mm) | 0,000002869 | 0,000003203 | ≤0,001 |
| P95 erro 3D (mm) | 0,000004723 | 0,000005685 | ≤0,005 |
| Dimensões ordenadas (mm) | 60,67 / 64,04 / 106,62 | 63,84 / 79,28 / 103,04 | — |
| Erro máximo relativo tamanho | **26,40%** | **12,00%** | ≤8% — falha ambos |
| Erro relativo volume | 15,48% | 1,08% | ≤20% |
| Malha fechada/finita | sim | sim | sim |

O pipeline automático encontrou 655 pontos marcantes medianos por foto, 11 pares aceitos, iniciou vistas 5/6 com 32 pontos 3D, mas registrou somente duas câmeras e **recusou exportar** por exigir três. Assim, as 7 métricas automáticas positivas não são mensuráveis; não são acertos. As imagens idênticas foram recusadas sem exportação. O recibo conta 12/15 verificações efetivamente avaliadas (12 calibradas, uma conclusão automática falha, duas negativas); não inclui as 7 métricas não atingidas. Resultado preservado como negativo.

Limites: os erros de dimensão não são erros de triangulação; a reconstrução nativa usa interseção de silhuetas discretas e estima eixos/escala, de modo que a forma pode alargar; sem ablação não se atribui a causa a um único componente. O objeto com poucas orientações adjacentes registráveis é um gargalo real no caso sintético. Próxima hipótese, em novos mundos e critérios: segmentar o diagnóstico do alinhamento/estimador de eixos vs suporte de silhueta e estudar registro incremental com vistas de sobreposição conhecidas, sem reduzir gates nem reusar R3 como holdout. Nenhuma garantia de acurácia física, metrologia, GUI, novas formas complexas, impressão ou instalação.

## Reprodução

Em checkout isolado deste candidato (sem modificar produto instalado), com Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, OpenCV headless 5.1.0.95 (cv2 5.1.0), scikit-image 0.26.0 e dependências, executar:

```bash
PYTHONPATH=. OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 python documentos/homologacao/fotogrametria-r3-native/benchmark.py pasta_saida_nova --repo .
```

A nova pasta deve inexistir; as seeds e critérios permanecem fixos. Não há modelo externo, treino, dado privado, pagamento, processamento de vídeo e nenhuma alteração do programa. A execução comprovada foi no servidor Linux; não é homologação do PC Windows.

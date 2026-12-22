# SCAN3D · próxima vista experimental V1

Sugere um azimute adicional para um objeto imóvel de bancada usando a casca visual já produzida. Não controla câmeras, sensores ou robôs, nem cria outro resultado 3D. O motor de regressão ajusta pesos sobre quatro sinais geométricos da projeção e a novidade angular. Espera projeção ortográfica, pitch 0°, azimutes informados, pelo menos duas vistas reais distintas e simetria desativada; fora do domínio abstém ou reporta erro de configuração sem trocar a reconstrução padrão. Ganho estimado não equivale ao ganho realmente observado.

A bancada usa `Vista.projetar`, `_projetar_volume` e `_dentro` nativos. Mede IoU de ocupação em sólidos virtuais conhecidos: 360 pares de treino em 4 famílias e 27 estados reservados em 3 famílias (banqueta, caixa L, anel), não peças físicas. A sugestão elevou o ganho médio de IoU a **0,09735**, contra **0,07659** da maior lacuna angular e **0,08718** da maior área projetada. Oráculo que testa todas as vistas: **0,13665**. Ainda perdeu para lacuna angular em 10 dos 27 estados e só venceu em 12; não promover. A reconstrução nativa gerou a mesma malha, vértices e faces idênticos com/sem a opção, em um fluxo real de bancada. 19 testes focais passaram.

```sh
PYTHONPATH=. python scripts/prova_vista_aprendida.py /tmp/scan-prova
python -m scan3d.escanear video.mp4 nova-saida --angulos-json azimutes.json --sem-simetria --pitch 0 --proxima-vista-modelo experiencias/proxima_vista_v1/modelo.json
```

Na API, passe `modelo_proxima_vista=...` para `scan3d.reconstrucao.reconstruir`. Para o CLI, os azimutes JSON precisam corresponder à ordem dos quadros analisados. O resultado aparece no relatório experimental, nunca como instrução automática. O GEP já usado pelo SCAN3D recebe métricas **só** se a prova for executada com `--registrar-gep`, sem nomes de geradores/caminhos de captura. Neste ambiente o núcleo externo GEP foi simulado no teste do adaptador; não houve escrita em grafo real, dispositivo físico, instalador ou homologação Windows.

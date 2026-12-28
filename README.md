# SCAN3D — visão, rastreio e modelagem 3D

**Idealização e desenvolvimento:** Douglas Corrêa Cavasso. Desenvolvido com apoio de IA.

**Estado: recuperação incremental, não homologado.** Aplicação local de escaneamento por fotos e vídeos, reconstrução, edição de malha e preparação para impressão. Os vinte arquivos originais do núcleo foram recuperados no pacote `scan3d/` a partir da raiz do próprio repositório. O pacote `scan3d/` é a única fonte ativa dos motores; as versões antigas estão no histórico Git. O servidor, a interface, as ferramentas operacionais e os testes recuperados foram incorporados ao mesmo repositório; Three.js e sua licença estão em `app/web/vendor/three/`. A execução integral com motores reais ainda precisa ser homologada.

- [Documentação técnica e histórico único](documentos/RECUPERACAO.md)

Para desenvolvimento, após preparar o ambiente Python com as dependências, execute `python iniciar_scan3d.py --check` para verificar arquivos e dependências. O inicializador usa o ambiente Python escolhido e não é instalador. Os motores externos e caminhos legados ainda precisam de validação. Não há instaladores homologados ou links de download binário disponíveis nesta etapa.

## English

SCAN3D is a local photo/video scanning, mesh reconstruction and editing application. Recovery in progress; not a certified release. Original core source files are preserved in `scan3d/`; the recovered server, interface, tools and tests are now in the same repository. Run `python iniciar_scan3d.py --check` after installing development dependencies. Native installers and runtime validation are pending.

- [Laboratorio candidato CAIN R24 de malhas exclusivamente sinteticas](documentos/CAIN-MESH-LAB.md)

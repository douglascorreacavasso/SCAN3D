# SCAN3D — visão, rastreio e modelagem 3D

**Idealização e desenvolvimento:** Douglas Corrêa Cavasso. Desenvolvido com apoio de IA.

**Estado: recuperação incremental, não homologado.** Aplicação local de escaneamento por fotos e vídeos, reconstrução, edição de malha e preparação para impressão. Os vinte arquivos originais do núcleo foram recuperados no pacote `scan3d/` a partir da raiz do próprio repositório. Os arquivos da raiz foram preservados temporariamente para reversão. A interface recuperada dos RAR ainda está no pacote local de integração, não integralmente neste Git.

- [Histórico da recuperação](documentos/RECUPERACAO.md)
- [Referências de terceiros](documentos/REFERENCIAS.md)

Para desenvolvimento, depois de reunir a interface e o núcleo, execute `python iniciar_scan3d.py --check` para verificar arquivos e dependências. O inicializador usa o ambiente Python escolhido e não é instalador. Os motores externos e caminhos legados ainda precisam de validação. Não há instaladores homologados ou links de download binário disponíveis nesta etapa.

## English

SCAN3D is a local photo/video scanning, mesh reconstruction and editing application. Recovery in progress; not a certified release. Original core source files are preserved in `scan3d/`; the recovered application interface is still in the local integration package. Run `python iniciar_scan3d.py --check` only after assembling the source tree and its dependencies. Native installers and runtime validation are pending.

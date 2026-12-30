# Changelog do ATROX Metadata Extractor

Todas as mudanças relevantes do ATROX Metadata Extractor (`recon.metadata_extractor`) são registradas neste arquivo.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e a ferramenta adota
[Versionamento Semântico](https://semver.org/lang/pt-BR/), independente da versão do ATROX. As tags desta
ferramenta têm o formato `metadata-extractor/vX.Y.Z`.

## [Não lançado]

## [0.1.1] - 2026-12-30

### Corrigido

- Um SIGTERM (tempo esgotado ou cancelamento pelo ATROX) no instante em que o resultado era escrito podia perder a saída.
  Agora a escrita termina antes de a ferramenta sair.

## [0.1.0] - 2026-12-21

### Adicionado

- Primeira versão alfa, catalogável pelo ATROX 0.1.0 com manifesto, perfil sugerido `host-safe`, 7 parâmetros
  tipados (arquivo ou pasta como alvo) e resultado estruturado (`[output] format = "json"`).
- Extração de metadados de JPEG (EXIF com GPS, XMP, comentário), PNG (`tEXt`, `zTXt`, `iTXt`, `eXIf`, `tIME`),
  TIFF, WebP (EXIF e XMP), PDF (dicionário Info, inclusive em object streams comprimidos e versões anteriores de
  atualizações incrementais, e XMP), docx, xlsx e pptx (propriedades, comentários, revisões controladas, planilhas
  e slides ocultos, anotações do apresentador, modelos e vínculos externos) e OpenDocument (`meta.xml`,
  comentários e alterações registradas).
- Tipo detectado pelo conteúdo, com observação quando a extensão indica outro tipo; identidade de cada arquivo com
  tipo, tamanho e SHA-256.
- Pessoas, empresa, software, datas, GPS em graus decimais, equipamento e número de série, caminhos internos e
  nomes de usuário e de máquina deduzidos desses caminhos, comentários e conteúdo oculto, com pontos de atenção de
  privacidade em três níveis e explicação curta.
- Pasta como alvo, recursiva, com limites de arquivos, profundidade, tamanho por arquivo, itens percorridos,
  leitura total e tempo; resultado parcial quando um limite é atingido ou a execução é interrompida (SIGTERM).
- Segurança: somente leitura sem seguir links simbólicos, XML com DOCTYPE ou ENTITY recusado antes da leitura,
  limites de descompressão, de membros e de razão de compressão em ZIP, limites de bytes analisados em PDF e
  caracteres de controle escapados antes de qualquer saída.
- Plano sem abrir conteúdo (`--plan`), saída em texto ou JSON (`schema_version` 1) e códigos de saída 0, 1, 2 e 3.
- API Python (`ExtractionService`) que devolve dataclasses, usada pela CLI.
- Documentação: `README.md` e `GUIA-DE-USO.md`.
- Testes automatizados sem rede, com arquivos de exemplo gerados durante os testes.

[Não lançado]: https://github.com/primosec/atrox/compare/metadata-extractor/v0.1.1...HEAD
[0.1.1]: https://github.com/primosec/atrox/compare/metadata-extractor/v0.1.0...metadata-extractor/v0.1.1
[0.1.0]: https://github.com/primosec/atrox/releases/tag/metadata-extractor/v0.1.0

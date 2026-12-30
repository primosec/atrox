# Changelog do ATROX Exposure Report

Todas as mudanças relevantes do ATROX Exposure Report (`reports.exposure_report`) são registradas neste arquivo.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e a ferramenta adota
[Versionamento Semântico](https://semver.org/lang/pt-BR/), independente da versão do ATROX. As tags desta
ferramenta têm o formato `exposure-report/vX.Y.Z`.

## [Não lançado]

## [0.1.1] - 2026-12-30

### Corrigido

- Um SIGTERM (tempo esgotado ou cancelamento pelo ATROX) no instante em que o resultado era escrito podia perder a saída.
  Agora a escrita termina antes de a ferramenta sair.

## [0.1.0] - 2026-12-21

### Adicionado

- Primeira versão alfa, catalogável pelo ATROX 0.1.0 com manifesto na categoria `reports`, perfil sugerido
  `host-safe`, 9 parâmetros tipados (dois do tipo `directory`) e resultado estruturado (`[output] format = "json"`).
- Leitura local de uma pasta com os JSON das ferramentas do ATROX: ATROX Recon, Tech Fingerprint, ASN Explorer, Port
  Inventory, Network Mapper, URL Collector e Metadata Extractor (`schema_version` 1). Sem nenhum tráfego de rede.
- Limites de profundidade de pastas, de quantidade de arquivos, de itens percorridos, de bytes por arquivo e no total,
  de aninhamento do JSON e de tempo; links simbólicos e arquivos especiais nunca são seguidos nem abertos.
- Reconhecimento por `tool.id` e `schema_version`; JSON só de plano, inválido, repetido, de ferramenta desconhecida
  ou de esquema não suportado vira observação, sem derrubar o relatório. UTF-8 e UTF-16 com BOM (redirecionamento do
  Windows PowerShell) são aceitos.
- Inventário consolidado de domínios e hosts, IPs, portas e serviços, tecnologias, ASN, prefixos, URLs de interesse e
  documentos, com as fontes de cada item; resultados mais velhos que `--max-age-days` ficam marcados como antigos.
- Achados normalizados com fonte, ativo, categoria, severidade (declarada pela ferramenta de origem ou por mapeamento
  conservador documentado), evidência e recomendação curta; filtro por severidade mínima.
- Relatório Markdown opcional (`--output-dir`) com sumário executivo, escopo e fontes, inventário, achados por
  severidade, seção por ferramenta, limitações e metodologia, criado com `O_EXCL`, `O_NOFOLLOW` e permissão `0600`,
  sem sobrescrever e recusando a pasta da própria ferramenta.
- Texto vindo dos JSON tratado como não confiável: caracteres de controle, Markdown e HTML escapados, links
  desarmados; valores mascarados pelas ferramentas continuam mascarados.
- Plano sem abrir os JSON (`--plan`), saída em texto ou JSON (`schema_version` 1), códigos de saída 0, 1, 2 e 3 e
  resultado parcial com SIGTERM.
- API Python (`ExposureReportService`) que devolve dataclasses, usada pela CLI.
- Documentação: `README.md` e `GUIA-DE-USO.md`.
- Testes automatizados sem rede, com fixtures montadas a partir dos formatos reais das sete ferramentas.

[Não lançado]: https://github.com/primosec/atrox/compare/exposure-report/v0.1.1...HEAD
[0.1.1]: https://github.com/primosec/atrox/compare/exposure-report/v0.1.0...exposure-report/v0.1.1
[0.1.0]: https://github.com/primosec/atrox/releases/tag/exposure-report/v0.1.0

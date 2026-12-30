# Changelog do ATROX ASN Explorer

Todas as mudanças relevantes do ATROX ASN Explorer (`recon.asn_explorer`) são registradas neste arquivo.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e a ferramenta adota
[Versionamento Semântico](https://semver.org/lang/pt-BR/), independente da versão do ATROX. As tags desta
ferramenta têm o formato `asn-explorer/vX.Y.Z`.

## [Não lançado]

## [0.2.1] - 2026-12-30

### Corrigido

- Um redirecionamento malformado de uma fonte, como `https://[`, causava erro interno. Agora vira falha dessa fonte.
- Um SIGTERM (tempo esgotado ou cancelamento pelo ATROX) no instante em que o resultado era escrito podia perder a saída.
  Agora a escrita termina antes de a ferramenta sair.

## [0.2.0] - 2026-12-21

### Corrigido

- Prefixos apareciam todos como retirados quando o RIPEstat estava atrasado (dados terminando antes do fim do período
  informado pela própria fonte, como em 21/12/2026). Ativos e retirados passam a ser medidos até o fim real dos dados,
  com observação explicando o atraso e `prefixes.window.data_end` no JSON.
- O JSON de `--plan` não trazia `tool` (id e versão), ao contrário das outras ferramentas e do JSON do resultado.

## [0.1.0] - 2026-12-18

### Adicionado

- Primeira versão alfa, catalogável pelo ATROX 0.1.0 com manifesto, perfil sugerido `host-safe`, 7 parâmetros
  tipados e resultado estruturado (`[output] format = "json"`).
- Alvo por ASN (`AS13335`, `13335` ou asdot `AS1.10`) ou por endereço IP público, trocado pelo ASN de origem no
  BGP; ASNs reservados, de documentação e de uso privado são recusados com a RFC correspondente.
- Registro do ASN pelo RDAP do registro regional indicado pelo diretório da IANA, inclusive registros nacionais
  (NIC.br, JPNIC, KRNIC): organização, país, faixa, situação, datas, descrição e contato de abuso, sem nomes de
  pessoas físicas.
- Dados de roteamento do RIPEstat: anúncio no BGP, prefixos IPv4 e IPv6 anunciados (com espaço de endereços,
  prefixos retirados no período e listagem limitada) e vizinhos BGP com posição e força.
- Somente HTTPS com TLS validado; redirecionamentos só dentro de domínios de registros conhecidos; respostas com
  tamanho e tempo limitados; o alvo nunca é contatado.
- Saída em texto ou JSON (`schema_version` 1), plano sem rede (`--plan`), consulta só ao registro
  (`--registry-only`) e códigos de saída 0, 1, 2 e 3.
- API Python (`ExplorerService`) que devolve dataclasses, usada pela CLI.
- Documentação: `README.md` e `GUIA-DE-USO.md`.
- Testes automatizados sem acesso à rede.

[Não lançado]: https://github.com/primosec/atrox/compare/asn-explorer/v0.2.1...HEAD
[0.2.1]: https://github.com/primosec/atrox/compare/asn-explorer/v0.2.0...asn-explorer/v0.2.1
[0.2.0]: https://github.com/primosec/atrox/compare/asn-explorer/v0.1.0...asn-explorer/v0.2.0
[0.1.0]: https://github.com/primosec/atrox/releases/tag/asn-explorer/v0.1.0

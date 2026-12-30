# Changelog do ATROX Recon

Todas as mudanças relevantes do ATROX Recon (`recon.atrox_recon`) são registradas neste arquivo.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e a ferramenta adota
[Versionamento Semântico](https://semver.org/lang/pt-BR/), independente da versão do ATROX. As tags desta
ferramenta têm o formato `atrox-recon/vX.Y.Z`.

## [Não lançado]

## [0.1.2] - 2026-12-30

### Corrigido

- Uma URL malformada, como `http://[`, no alvo ou em um redirecionamento do servidor causava erro interno. Agora o
  alvo é recusado com código 2 e o redirecionamento não é seguido.
- Um SIGTERM (tempo esgotado ou cancelamento pelo ATROX) no instante em que o resultado era escrito podia perder a saída.
  Agora a escrita termina antes de a ferramenta sair.

## [0.1.1] - 2026-12-21

### Corrigido

- A ajuda de `--version` aparecia em inglês ("show program's version number and exit").

## [0.1.0] - 2026-12-17

### Adicionado

- Primeira versão alfa, catalogável pelo ATROX 0.1.0 com manifesto, perfil sugerido `host-safe` e 14 parâmetros
  tipados.
- Inteligência de domínio: validação de domínio (IDNA), IPv4, IPv6 e URL http(s); estimativa do domínio
  principal.
- Mapeamento DNS com cliente UDP/TCP próprio: A, AAAA, CNAME, MX, NS, TXT, SOA, DMARC e endereços dos servidores
  MX e NS, com alertas de inconsistência, SPF e DMARC.
- Registro RDAP pelo bootstrap da IANA: registrador, datas, estados, DNSSEC e alertas de expiração.
- Inteligência de IP e ASN pelo RDAP dos RIRs e pela Team Cymru via DNS.
- Coleta de subdomínios informados e por Certificate Transparency (`crt.sh`, opcional).
- Inspeção TLS (ativa, opcional) com parser X.509 próprio e leitura sem validação somente com
  `--tls-inspect-invalid`.
- Análise de cabeçalhos HTTP (ativa, opcional): cabeçalhos de segurança, cookies, CORS, tecnologias expostas e
  redirecionamento para HTTPS.
- Plano de consultas sem rede (`--plan`), cancelamento por sinal e por tempo total, resultados parciais por
  módulo e códigos de saída 0, 1, 2 e 3.
- Relatórios JSON (`schema_version` 1), TXT e HTML com permissão 0600.
- API Python (`ReconService`) que devolve dataclasses, usada pela CLI.
- Testes automatizados sem acesso à rede.

[Não lançado]: https://github.com/primosec/atrox/compare/atrox-recon/v0.1.2...HEAD
[0.1.2]: https://github.com/primosec/atrox/compare/atrox-recon/v0.1.1...atrox-recon/v0.1.2
[0.1.1]: https://github.com/primosec/atrox/compare/atrox-recon/v0.1.0...atrox-recon/v0.1.1
[0.1.0]: https://github.com/primosec/atrox/releases/tag/atrox-recon/v0.1.0

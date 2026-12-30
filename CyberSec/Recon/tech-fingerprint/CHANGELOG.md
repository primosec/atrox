# Changelog do ATROX Tech Fingerprint

Todas as mudanças relevantes do ATROX Tech Fingerprint (`recon.tech_fingerprint`) são registradas neste arquivo.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e a ferramenta adota
[Versionamento Semântico](https://semver.org/lang/pt-BR/), independente da versão do ATROX. As tags desta
ferramenta têm o formato `tech-fingerprint/vX.Y.Z`.

## [Não lançado]

## [0.2.1] - 2026-12-30

### Corrigido

- Uma URL malformada, como `http://[`, no alvo ou em um redirecionamento do servidor encerrava a ferramenta com erro
  interno. Agora o alvo é recusado com código 2 e o redirecionamento não é seguido.
- Um SIGTERM (tempo esgotado ou cancelamento pelo ATROX) no instante em que o resultado era escrito podia perder a saída.
  Agora a escrita termina antes de a ferramenta sair.

## [0.2.0] - 2026-12-21

### Corrigido

- O cabeçalho `User-Agent` tinha caracteres acentuados, que o `http.client` envia em latin-1; servidores com
  firewall de aplicação podiam recusar a requisição (HTTP 403) e mascarar as tecnologias reais. Agora o valor é
  somente ASCII.
- O JSON de `--plan` não trazia `tool` (id e versão), ao contrário das outras ferramentas e do JSON do resultado.

## [0.1.0] - 2026-12-18

### Adicionado

- Primeira versão alfa, catalogável pelo ATROX 0.1.0 com manifesto, perfil sugerido `host-safe`, 7 parâmetros
  tipados e resultado estruturado (`[output] format = "json"`).
- Identificação de tecnologias por cabeçalhos, cookies, meta tags, scripts, folhas de estilo e HTML, com
  evidência, confiança, versão quando visível e tecnologias inferidas (por exemplo Next.js implica React).
- Catálogo próprio de assinaturas em `tech_fingerprint/data/signatures.toml`, validado ao carregar.
- Uma requisição GET por execução, com redirecionamentos somente dentro do mesmo site, corpo limitado e lido
  parcialmente quando passa do limite, e certificado TLS validado por padrão (`--tls-no-verify` só com opção).
- Observação quando um redirecionamento rebaixa a página de HTTPS para HTTP.
- Documentação: `README.md` e `GUIA-DE-USO.md`.
- Declarações do servidor que nenhuma assinatura reconhece (`Server`, `X-Powered-By`, `X-Generator`, meta
  `generator`) e lista de versões expostas.
- Saída em texto ou JSON (`schema_version` 1), plano sem rede (`--plan`) e códigos de saída 0, 1, 2 e 3.
- API Python (`FingerprintService`) que devolve dataclasses, usada pela CLI.
- Testes automatizados sem acesso à rede.

[Não lançado]: https://github.com/primosec/atrox/compare/tech-fingerprint/v0.2.1...HEAD
[0.2.1]: https://github.com/primosec/atrox/compare/tech-fingerprint/v0.2.0...tech-fingerprint/v0.2.1
[0.2.0]: https://github.com/primosec/atrox/compare/tech-fingerprint/v0.1.0...tech-fingerprint/v0.2.0
[0.1.0]: https://github.com/primosec/atrox/releases/tag/tech-fingerprint/v0.1.0

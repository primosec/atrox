# Changelog do ATROX URL Collector

Todas as mudanças relevantes do ATROX URL Collector (`recon.url_collector`) são registradas neste arquivo.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e a ferramenta adota
[Versionamento Semântico](https://semver.org/lang/pt-BR/), independente da versão do ATROX. As tags desta
ferramenta têm o formato `url-collector/vX.Y.Z`.

## [Não lançado]

## [0.1.1] - 2026-12-30

### Corrigido

- Um redirecionamento malformado da Wayback Machine, como `https://[`, causava erro interno. Agora vira falha da fonte.
- Um SIGTERM (tempo esgotado ou cancelamento pelo ATROX) no instante em que o resultado era escrito podia perder a saída.
  Agora a escrita termina antes de a ferramenta sair.

## [0.1.0] - 2026-12-21

### Adicionado

- Primeira versão alfa, catalogável pelo ATROX 0.1.0 com manifesto, perfil sugerido `host-safe`, 9 parâmetros
  tipados (um deles do tipo `file` e outro do tipo `directory`) e resultado estruturado (`[output] format = "json"`).
- Fonte local: extrai URLs de qualquer arquivo de texto (lista, HTML salvo com entidades, JSON com `\/`, saída de
  outras ferramentas), com até 16 MiB lidos, sem seguir link simbólico e sem bloquear em FIFO.
- Fonte opcional de terceiros: índice CDX da Wayback Machine (`collapse=urlkey`, só o campo `original`), com TLS
  validado, redirecionamento só para `archive.org`, limite de linhas, de bytes e de tempo. Sem `--wayback`, nenhum
  tráfego de rede. O alvo nunca é contatado.
- Normalização (esquema e host em minúsculas, IDNA, porta padrão e fragmento removidos, caminho com percent-encoding),
  remoção de repetidas, escopo por domínio com subdomínios opcionais e recusa de esquemas que não sejam http e https.
- Organização por host, por tipo de arquivo (12 categorias, inclusive backups e configuração), por nome de parâmetro
  com contagem e por caminhos de interesse para teste autorizado (admin, login, API, GraphQL, documentação de API,
  controle de versão, envio de arquivos, depuração, backup, configuração e mapas de código-fonte).
- Parâmetros que parecem sensíveis (pelo nome ou por valores com formato de JWT e chaves conhecidas) aparecem só pelo
  nome; o valor vira `***` em todas as saídas. Usuário e senha embutidos na URL são removidos e contados.
- Exportação opcional da lista limpa (`--export-dir`) em arquivo novo com permissão `0600`, sem sobrescrever nada.
- Plano sem rede (`--plan`), saída em texto ou JSON (`schema_version` 1), códigos de saída 0, 1, 2 e 3 e resultado
  parcial com SIGTERM.
- API Python (`CollectorService`) que devolve dataclasses, usada pela CLI.
- Documentação: `README.md` e `GUIA-DE-USO.md`.
- Testes automatizados sem rede, com o cliente HTTPS testado por conexões simuladas.

[Não lançado]: https://github.com/primosec/atrox/compare/url-collector/v0.1.1...HEAD
[0.1.1]: https://github.com/primosec/atrox/compare/url-collector/v0.1.0...url-collector/v0.1.1
[0.1.0]: https://github.com/primosec/atrox/releases/tag/url-collector/v0.1.0

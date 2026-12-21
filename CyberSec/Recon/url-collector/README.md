# ATROX URL Collector

Ferramenta 13 da lista OSINT do ATROX CyberSec Workbench. Organiza URLs públicas de um domínio para reconhecimento
autorizado: junta as URLs de um arquivo local e, por opção, do índice da Wayback Machine, limpa, remove repetidas,
aplica o escopo e agrupa o que importa para um teste. **O alvo nunca é contatado.**

| Campo | Valor |
| --- | --- |
| Identificador | `recon.url_collector` |
| Versão | 0.1.0 (alfa) |
| Categoria | `recon` (risco base médio) |
| Linguagem | Python 3.11 ou superior, somente biblioteca padrão |
| Ponto de entrada | `main.py` |
| Perfil sugerido | `host-safe` (sugestão; a aprovação é sempre humana) |
| Resultado estruturado | `[output] format = "json"` (campos na tela de resultado do ATROX) |

## Objetivos

- Transformar listas soltas de URLs (de um crawler, de um proxy, de um HTML salvo, de outra ferramenta) em um
  inventário limpo e sem repetição.
- Mostrar de relance onde olhar primeiro: painéis, login, APIs, documentação de API, `.git`, backups, arquivos de
  configuração e mapas de código-fonte.
- Listar os nomes de parâmetros, que são a matéria-prima de testes de entrada, sem nunca expor valores sensíveis.
- Fazer tudo isso sem tocar no alvo e, por padrão, sem nenhum tráfego de rede.

## Funcionalidades e tráfego de rede

| Etapa | Tráfego | O que faz |
| --- | --- | --- |
| Plano (`--plan`) | nenhum | Valida as opções, confere se o arquivo e a pasta de exportação existem e mostra o que será feito |
| Arquivo local (`--input`) | nenhum | Lê até 16 MiB e extrai as URLs com esquema (`https://`, `http://`, outros são contados e recusados) |
| Wayback Machine (`--wayback`) | **passivo, terceiros** | Uma consulta HTTPS ao índice CDX de `web.archive.org`; o alvo não é contatado |
| Organização | nenhum | Normaliza, remove repetidas, aplica o escopo e agrupa |
| Exportação (`--export-dir`) | nenhum | Grava a lista limpa em um arquivo novo, permissão `0600` |

A consulta à Wayback Machine pede só o campo `original`, com `collapse=urlkey` (uma linha por URL), `matchType=host`
(ou `domain` com `--subdomains`) e `limit`. TLS é sempre validado e redirecionamentos só são seguidos dentro de
`archive.org`, no máximo 3. O `User-Agent` é genérico e somente ASCII (`ATROX-URL-Collector/0.1.0 (passive web archive
lookup)`), sem dados do usuário.

### Processamento

| Passo | Regra |
| --- | --- |
| Extração | URLs com esquema em qualquer texto; entidades HTML (`&amp;`) e barras escapadas de JSON (`\/`) são desfeitas; pontuação final e parênteses sem par são removidos |
| Esquema | Só `http` e `https`; `ftp`, `file` e outros são contados como recusados |
| Host | Minúsculas, ponto final removido, nomes internacionais em IDNA (`münchen.de` vira `xn--mnchen-3ya.de`), IPv6 entre colchetes |
| Porta | Removida quando é a padrão do esquema (80 em http, 443 em https) |
| Caminho | Percent-encoding de espaços, acentos, controles e caracteres inseguros; vazio vira `/` |
| Fragmento | Removido (`#...` nunca chega ao servidor) |
| Credenciais | `usuário:senha@` é removido e contado em Observações |
| Parâmetros sensíveis | Nome mantido, valor trocado por `***` em todas as saídas |
| Repetidas | Comparadas depois da normalização e da máscara |
| Escopo | Com `--domain`, só o domínio exato; com `--subdomains`, também os subdomínios; o resto é contado e descartado |

Um parâmetro parece sensível quando o nome contém, por exemplo, `token`, `secret`, `pass`, `senha`, `session`,
`apikey`, `signature`, `cookie` ou `csrf`, ou é uma palavra como `key`, `auth`, `sig`, `sid`, `otp`, `pin`, `code` ou
`chave`. Também é tratado como sensível qualquer valor com formato de JWT, de chave AWS (`AKIA...`), de token do GitHub
(`ghp_...`), do Slack (`xox...`) ou do Google (`AIza...`).

### Categorias por tipo de arquivo

| Categoria (`category` no JSON) | Exemplos |
| --- | --- |
| Páginas e rotas (`pages`) | `/`, `/sobre`, `.html`, `.htm` |
| Código de servidor (`server_code`) | `.php`, `.asp`, `.aspx`, `.jsp`, `.do`, `.cgi`, `.py` |
| Scripts (`scripts`) | `.js`, `.mjs`, `.ts`, `.map`, `.wasm` |
| Estilos (`styles`) | `.css`, `.scss`, `.less` |
| Imagens (`images`) | `.png`, `.jpg`, `.svg`, `.webp`, `.ico` |
| Documentos (`documents`) | `.pdf`, `.docx`, `.xlsx`, `.txt`, `.md` |
| Dados (`data`) | `.json`, `.xml`, `.csv`, `.rss`, `.sqlite` |
| Compactados (`archives`) | `.zip`, `.tar.gz`, `.7z`, `.war`, `.jar` |
| Backups e cópias (`backups`) | `.bak`, `.old`, `.orig`, `.swp`, `.sql`, `.dump`, nome terminado em `~` |
| Configuração (`config`) | `.env` e variações, `.ini`, `.yml`, `.conf`, `.toml`, `.htaccess`, `web.config` |
| Fontes e mídia (`media`) | `.woff2`, `.ttf`, `.mp4`, `.mp3` |
| Outros (`other`) | Qualquer outra extensão |

### Caminhos de interesse

| Motivo (`reasons` no JSON) | O que dispara |
| --- | --- |
| painel administrativo (`admin`) | `admin`, `wp-admin`, `phpmyadmin`, `adminer`, `painel`, `manager`, `console` |
| login e autenticação (`login`) | `login`, `signin`, `sign-in`, `sso`, `oauth`, `auth`, `saml` |
| API (`api`) | segmento `api`, `apis` ou `rest` |
| GraphQL (`graphql`) | `graphql`, `graphiql` |
| documentação de API (`api_docs`) | `swagger`, `openapi`, `redoc`, `api-docs` |
| controle de versão exposto (`version_control`) | `.git`, `.gitignore`, `.svn`, `.hg`, `.bzr` |
| envio de arquivos (`upload`) | `upload`, `uploads`, `anexos` |
| depuração ou diagnóstico (`debug`) | `debug`, `phpinfo`, `trace`, `actuator`, `server-status`, `elmah` |
| backup ou cópia (`backup`) | categoria de backups ou segmento `backup`, `bkp`, `dump` |
| arquivo de configuração (`config`) | categoria de configuração |
| mapa de código-fonte (`source_map`) | extensão `.map` |

As palavras são comparadas por segmento do caminho, separadas por `-`, `_` e `.`, para que `/blog/digital-tips` não
vire `.git` nem `/the-rest-of-us` vire API. Um caminho de interesse é uma pista para teste autorizado, não uma
vulnerabilidade confirmada.

## Estrutura interna

```text
url-collector/
├── atrox-tool.toml              manifesto lido pelo ATROX (9 parâmetros tipados, [output])
├── main.py                      ponto de entrada
├── url_collector/
│   ├── domain/                  hosts e escopo, extração, normalização, sensibilidade, categorias, interesse,
│   │                            entrada com contagem de descartes, organização, resultado, erros
│   ├── application/             opções e limites, contratos (typing.Protocol), plano e CollectorService
│   ├── infrastructure/          leitura do arquivo, cliente HTTPS de texto, Wayback Machine, exportação, relógio
│   ├── reports/                 saída em texto, JSON e campos de resultado do ATROX
│   ├── cli/                     argumentos e fluxo da linha de comando
│   ├── composition.py           montagem das dependências
│   └── api.py                   API pública para uso em Python
└── tests/                       testes sem rede
```

As camadas seguem a regra de dependência da Clean Architecture: `domain` não importa nada do projeto,
`application` depende só do domínio e de portas (`typing.Protocol`), e a infraestrutura implementa essas portas.

## Dependências

Nenhuma dependência de execução, só a biblioteca padrão (`http.client`, `ssl`, `urllib.parse`, `html`, `re`). O
ATROX executa ferramentas com o `python3` do sistema e não instala pacotes, por isso o `requirements.txt` está vazio.

Para desenvolvimento: `pytest`, `ruff` e `mypy`, os mesmos do ambiente do workbench (`.venv`).

## Instalação

Não há instalação. Basta Python 3.11 ou superior:

```bash
python3 --version
python3 main.py --help
```

## Execução

```bash
python3 main.py [--input ARQUIVO] [--wayback] [opções]
```

Pelo menos uma fonte é obrigatória: `--input`, `--wayback` ou as duas.

| Opção | Efeito |
| --- | --- |
| `--input ARQUIVO` | Arquivo local de texto, até 16 MiB; link simbólico, pasta, FIFO e dispositivo são recusados |
| `--domain DOMÍNIO` | Domínio do escopo (`example.com`); obrigatório com `--wayback` |
| `--subdomains` | Inclui os subdomínios no escopo |
| `--wayback` | Consulta a Wayback Machine (tráfego passivo para terceiros) |
| `--wayback-limit N` | Máximo de URLs pedidas, 1 a 50000 (padrão 5000) |
| `--wayback-timeout S` | Tempo máximo da consulta, 5 a 120 segundos (padrão 60) |
| `--export-dir PASTA` | Cria nesta pasta `urls-<domínio>-<data UTC>.txt` com a lista limpa, permissão `0600` |
| `--plan` | Mostra o que seria feito e sai, **sem rede** e sem ler o conteúdo do arquivo |
| `--format text\|json` | Saída padrão legível (padrão) ou JSON puro |
| `--version` | Mostra a versão e sai |

Sem `--domain`, todas as URLs http e https do arquivo são mantidas, de qualquer host, e o plano avisa.

Códigos de saída: `0` URLs organizadas, completo ou parcial (por exemplo, a Wayback Machine falhou mas o arquivo
trouxe URLs); `1` nenhuma URL obtida; `2` entrada inválida (fonte ausente, domínio inválido, arquivo inexistente ou
link simbólico, pasta de exportação inválida); `3` interrompido (Ctrl+C ou SIGTERM), com o resultado parcial.

## Exemplos de uso

```bash
python3 main.py --input=urls.txt --domain=example.com --plan
python3 main.py --input=urls.txt --domain=example.com
python3 main.py --input=pagina-salva.html --domain=example.com --subdomains
python3 main.py --domain=example.com --wayback --wayback-limit=2000
python3 main.py --input=urls.txt --domain=example.com --wayback --export-dir=/tmp/saida --format=json > urls.json
```

## Exemplo de saída

Execução real de `python3 main.py --input=amostra.txt --domain=example.com --subdomains --export-dir=export` em
21/12/2026, com um arquivo de teste de 23 linhas (o plano impresso antes do resultado foi omitido e a lista de cada
seção foi encurtada):

```text
Resumo
------
  Escopo                  example.com e subdomínios
  Situação                concluído
  Fonte                   arquivo local: 22 candidata(s), 19 nova(s)
  URLs únicas             19
  Hosts                   3
  Descartadas             1 repetida(s), 1 fora do escopo, 1 com esquema recusado (só http e https)
  Caminhos de interesse   12
  Parâmetros distintos    9
  Duração                 0.00 s

Hosts
-----
       17  example.com
        1  www.example.com
        1  xn--mnchen-3ya.example.com

Por tipo de arquivo
-------------------
  Código de servidor (3)
      https://example.com/debug/phpinfo.php
      https://example.com/upload.php?file=a.txt&senha=***
      https://www.example.com/wp-admin/admin-ajax.php?action=x&api_key=***
  Backups e cópias (1)
      https://example.com/index.php.bak

Caminhos de interesse
---------------------
  http://example.com/login?next=/painel&session=***  [login e autenticação]
  https://example.com/.git/config  [controle de versão exposto]
  https://example.com/swagger-ui/index.html  [documentação de API]
  Caminhos de interesse são pistas para teste autorizado, não vulnerabilidades confirmadas.

Parâmetros que parecem sensíveis
--------------------------------
  api_key (1)
  senha (1)
  session (1)
  token (1)
  Valores de parâmetros sensíveis aparecem como *** e nunca são mostrados.

Observações
-----------
  1 URL(s) traziam usuário ou senha embutidos; as credenciais foram removidas e não aparecem em nenhuma saída
  4 URL(s) com valor sensível mascarado. Valores de parâmetros sensíveis aparecem como *** e nunca são mostrados.
```

## Saída JSON

`--format=json` escreve um único objeto no stdout, com `schema_version` 1. Os nomes das chaves e os códigos
(`status`, `category`, `reasons`) são estáveis e em inglês, para leitura por outras ferramentas; os rótulos em
português ficam em `label` e nas descrições.

| Chave | Conteúdo |
| --- | --- |
| `schema_version` | `1` |
| `tool` | `id` e `version` da ferramenta |
| `scope` | `domain` (ou `null`) e `include_subdomains` |
| `plan` | `sources` (`kind` `file` ou `wayback`, `location`), `traffic` (`none` ou `passive-third-party`), `traffic_description`, `limits`, `export_dir` e `notes` |
| `status` | `ok`, `partial` (alguma fonte falhou ou foi limitada), `interrupted` ou `failed` (nenhuma URL) |
| `started_at`, `finished_at`, `duration_seconds` | Datas em UTC (ISO 8601) e duração |
| `sources` | Por fonte: `kind`, `location` (caminho ou URL consultada), `status` (`ok`, `truncated`, `failed`, `interrupted`, `skipped`), `candidates`, `accepted` e `detail` |
| `counts` | `candidates`, `unique`, `hosts`, `duplicate`, `out_of_scope`, `refused_scheme`, `invalid`, `too_long`, `over_limit`, `credentials_removed`, `masked_urls`, `interesting`, `parameters` e `sensitive_parameters` |
| `hosts`, `unlisted_hosts` | `host` (com a porta, se não for a padrão) e `urls`, do maior para o menor |
| `categories` | `category`, `label`, `count` e até 20 `examples` |
| `parameters`, `unlisted_parameters` | `name`, `count` (URLs em que aparece) e `sensitive` |
| `sensitive_parameters` | `name` e `count`; nunca o valor |
| `interesting`, `unlisted_interesting` | `url`, `category` e `reasons` |
| `urls`, `unlisted_urls` | Lista limpa e ordenada (valores sensíveis como `***`) e quantas ficaram de fora pelo limite de tamanho |
| `export` | `path`, `urls` e `error`, ou `null` sem `--export-dir` |
| `observations` | Avisos em texto |

As listas do JSON têm limites de tamanho para que a saída inteira fique abaixo de 1 MiB, o limite do perfil
`host-safe`; o que passar aparece nas chaves `unlisted_*`. A lista completa sai com `--export-dir`. Com `--plan`, o
objeto tem só `schema_version`, `tool`, `scope` e `plan`.

## Testes

```bash
cd CyberSec/Recon/url-collector
../../../.venv/bin/pytest
../../../.venv/bin/ruff check .
../../../.venv/bin/ruff format --check .
../../../.venv/bin/mypy
```

Uma fixture automática bloqueia qualquer conexão e o DNS. O cliente HTTPS é testado com conexões simuladas
(redirecionamentos confiáveis e recusados, laço, erros HTTP com o texto da página de erro limpo, TLS, tempo total,
resposta truncada, interrupção). Há testes de extração, normalização, máscara, escopo, categorias, caminhos de
interesse, leitura sem seguir link nem bloquear em FIFO, exportação `0600` sem sobrescrever, SIGTERM com resultado
parcial e um caso de pior cenário que confere os limites de 1 MiB da saída e de 64 KiB do resultado do ATROX.
`test_manifest.py` valida o manifesto com o leitor real do ATROX, confere se nenhuma flag seria mascarada no histórico
e se a versão do código, a do manifesto e a do CHANGELOG são iguais.

## Versionamento

A ferramenta segue o Versionamento Semântico, independente da versão do ATROX. As mudanças ficam no
[CHANGELOG.md](CHANGELOG.md) e as tags têm o formato `url-collector/vX.Y.Z`.

| Mudança | Versão |
| --- | --- |
| Correção, nova extensão ou nova palavra de interesse, sem mudar parâmetros nem o JSON | patch (`0.1.1`) |
| Nova fonte, categoria, chave do JSON ou parâmetro, compatível com o uso anterior | minor (`0.2.0`) |
| Parâmetro renomeado ou removido, ou mudança incompatível no JSON (`schema_version`) | major (a partir de `1.0.0`) |

Para lançar uma versão, altere a versão em `url_collector/__init__.py` e em `atrox-tool.toml`, mova as entradas de
"Não lançado" para a nova seção do CHANGELOG e crie a tag. O processo completo está em
[docs/releases.md](../../../docs/releases.md). Mudar o código do pacote não altera o hash do `main.py`, então não
exige nova aprovação no ATROX. Mudar o `main.py` exige.

## Integração com o ATROX

### Catálogo e execução

```bash
atrox dirs add /home/primo/Documentos/sec/workbench/CyberSec
atrox scan
atrox tools show <id>
atrox tools approve <id>
atrox run <id> --param input=/caminho/urls.txt --param domain=example.com --param plan=true
atrox run <id> --param input=/caminho/urls.txt --param domain=example.com
atrox run <id> --param domain=example.com --param wayback=true --param wayback_limit=2000
atrox run <id> --param input=/caminho/urls.txt --param domain=example.com --param export_dir=/caminho/saida
```

O `<id>` é o número do catálogo exibido por `atrox tools list`. O manifesto declara 9 parâmetros tipados (`input`,
`domain`, `subdomains`, `wayback`, `wayback_limit`, `wayback_timeout`, `export_dir`, `plan`, `output_format`), e a
interface gráfica monta o formulário a partir deles. `input` é do tipo `file` e `export_dir` do tipo `directory`: o
ATROX exige caminho absoluto e confere a existência no plano. O ATROX segue links nessa conferência, mas a ferramenta
não: um link simbólico em `input` termina com código 2.

Ao final da execução, o ATROX mostra os campos do resultado estruturado:

| Campo | Quando aparece |
| --- | --- |
| `Escopo`, `Situação`, `Tráfego`, `Fontes`, `URLs únicas`, `Hosts`, `Caminhos de interesse` | Sempre |
| `Descartadas` | Quando alguma URL foi descartada |
| `Principais hosts`, `Por tipo de arquivo`, `Parâmetros mais comuns` | Quando há URLs |
| `Interesse por motivo`, `Exemplos de interesse` | Quando há caminho de interesse |
| `Parâmetros sensíveis (valores ocultos)` | Quando algum parâmetro parece sensível; só nomes e contagens |
| `Lista exportada` | Com `export_dir`, quando o arquivo foi criado |
| `Observações` | Quando houver |

Cada campo tem no máximo 2000 caracteres; as listas mostram até 15 itens. O arquivo de resultado só é escrito quando
o ATROX define `ATROX_RESULT_FILE`. Ele é aberto com `O_NOFOLLOW` e permissão `0600`. Uma falha ao escrevê-lo vira
aviso no stderr e não altera o código de saída. Com `plan`, nenhum resultado estruturado é gravado.

### API Python

```python
from pathlib import Path

from url_collector.api import CollectionOptions, create_collector_service

service = create_collector_service()
options = CollectionOptions(input_path=Path("/caminho/urls.txt"), domain="example.com", include_subdomains=True)
plan = service.plan(options)
result = service.collect(options)

result.organization.urls
[(entry.url, [interest.value for interest in entry.interests]) for entry in result.organization.interesting]
```

- `collect` devolve `CollectionResult` (dataclasses imutáveis), nunca texto. Opção ou arquivo inválido levanta
  `InvalidInputError` (ou `InputFileError` e `ExportError`, que são subclasses); falha da Wayback Machine vira
  `SourceReport` com `status` `failed`, sem exceção.
- `plan` não acessa a rede nem lê o conteúdo do arquivo e serve para a tela de confirmação.
- Leitura do arquivo, Wayback Machine, exportação e relógio são portas (`typing.Protocol`), então a GUI e os testes
  podem injetar outras.

## Limitações conhecidas

- Só URLs com esquema são extraídas. Links relativos de um HTML (`href="/admin"`) e hosts soltos (`example.com/x`)
  não entram, porque não há base confiável para completá-los.
- A máscara olha nomes e alguns formatos de valor da query string. Segredos dentro do caminho (`/reset/<token>`) não
  são detectados.
- Parâmetros iguais em ordem diferente geram URLs diferentes; a normalização não reordena a query string.
- A Wayback Machine mostra o que foi arquivado, não o que existe hoje. URLs antigas podem não responder mais, e a
  consulta pode falhar quando o serviço está fora do ar (HTTP 503) ou limitando a taxa (HTTP 429).
- O limite de linhas da Wayback Machine corta a lista na ordem do índice; com muitos resultados, use um limite maior
  ou um domínio mais específico.
- Uma execução guarda até 50 mil URLs únicas e lê até 200 mil candidatas por fonte.

## Considerações de segurança

- **O alvo nunca é contatado.** Sem `--wayback` não há tráfego de rede algum; com ele, há uma única consulta HTTPS a
  um serviço público de terceiros.
- Use o resultado somente em escopo autorizado. Encontrar uma URL não autoriza testá-la.
- TLS sempre validado, sem opção de desligar; redirecionamento só para `archive.org`; resposta limitada a 16 MiB e
  ao tempo pedido (até 120 s, dentro dos 300 s do `host-safe`).
- O arquivo de entrada é aberto com `O_NOFOLLOW` e `O_NONBLOCK`, conferido como arquivo comum e lido até 16 MiB.
- A exportação cria um arquivo novo (`O_EXCL`, `O_NOFOLLOW`, `0600`), nunca sobrescreve, recusa pasta que seja link
  simbólico e recusa a pasta da própria ferramenta, para que nada gerado vá parar no repositório.
- Valores de parâmetros sensíveis e credenciais embutidas nunca aparecem no terminal, no JSON, no arquivo exportado
  nem no resultado do ATROX.
- Caracteres de controle e sequências de terminal são escapados (`\x1b`) ou viram percent-encoding antes de qualquer
  saída. Nomes de parâmetro são limitados a 64 caracteres e URLs a 2048.
- Sem `shell`, sem `subprocess`, sem `eval`. Argumentos validados (`argparse`, faixas, IDNA).

# ATROX Exposure Report

Ferramenta 15 da lista OSINT do ATROX CyberSec Workbench. Junta os resultados JSON das outras ferramentas do ATROX em
um relatório único da superfície de exposição: o que existe (inventário de ativos), o que chama atenção (achados com
severidade, evidência e recomendação) e de onde veio cada informação. **Nenhum tráfego de rede: só leitura local.**

| Campo | Valor |
| --- | --- |
| Identificador | `reports.exposure_report` |
| Versão | 0.1.0 (alfa) |
| Categoria | `reports` (risco base baixo) |
| Linguagem | Python 3.11 ou superior, somente biblioteca padrão |
| Ponto de entrada | `main.py` |
| Perfil sugerido | `host-safe` (sugestão; a aprovação é sempre humana) |
| Resultado estruturado | `[output] format = "json"` (campos na tela de resultado do ATROX) |

## Objetivos

- Consolidar em um só lugar o que o Recon, o Tech Fingerprint, o ASN Explorer, o Port Inventory, o Network Mapper, o
  URL Collector e o Metadata Extractor já descobriram sobre um alvo autorizado.
- Mostrar a fonte e a data de cada informação e marcar o que está velho demais para confiar.
- Ordenar os achados por severidade, sem inventar vulnerabilidade: cada achado é um indício para revisão, com a
  evidência que a ferramenta de origem registrou.
- Entregar um Markdown pronto para anexar a um relatório de teste, seguro mesmo quando o conteúdo dos JSON é hostil.

## Funcionalidades e tráfego de rede

| Etapa | Tráfego | O que faz |
| --- | --- | --- |
| Plano (`--plan`) | nenhum | Valida as opções, lista os `.json` que seriam lidos e o que seria gerado, sem abrir o conteúdo |
| Leitura | nenhum | Percorre a pasta com limites, abre cada `.json` sem seguir link e valida o documento |
| Reconhecimento | nenhum | Identifica a ferramenta por `tool.id` e a versão do formato por `schema_version` |
| Consolidação | nenhum | Une ativos e achados iguais vindos de fontes diferentes e marca resultados antigos |
| Relatório (`--output-dir`) | nenhum | Grava um Markdown novo, permissão `0600`, sem sobrescrever |

### Ferramentas reconhecidas

| Ferramenta | `tool.id` | `schema_version` | O que entra no relatório |
| --- | --- | --- | --- |
| ATROX Recon | `recon.atrox_recon` | 1 | Domínio, IPs do DNS, servidores de nomes e MX, subdomínios, ASN e prefixos dos IPs, serviço TLS, URL e tecnologias do módulo HTTP, achados (`findings`) |
| ATROX Tech Fingerprint | `recon.tech_fingerprint` | 1 | Host e URL final, tecnologias e declarações sem assinatura, versões expostas |
| ATROX ASN Explorer | `recon.asn_explorer` | 1 | ASN com organização, país, registro, anúncio BGP e contato de abuso; prefixos listados |
| ATROX Port Inventory | `recon.port_inventory` | 1 | Hosts que responderam, portas abertas com serviço, banner e ponto de atenção |
| ATROX Network Mapper | `network.network_mapper` | 1 | Hosts ativos com marcadores (gateway, este computador), fabricante e MAC, portas abertas |
| ATROX URL Collector | `recon.url_collector` | 1 | Hosts, URLs de interesse com motivos, parâmetros sensíveis (só o nome) e credenciais removidas |
| ATROX Metadata Extractor | `recon.metadata_extractor` | 1 | Documentos analisados, o que cada um revela e os achados de metadados |

Arquivos que não entram na consolidação viram observação, com o motivo, e não derrubam o relatório:

| Motivo (`reason` no JSON) | Quando |
| --- | --- |
| `plan_only` | JSON gerado com `--plan` (tem `plan` e não tem `status`) |
| `no_tool`, `unknown_tool` | Sem `tool.id` ou com uma ferramenta que esta versão não conhece |
| `unsupported_schema` | `schema_version` ausente ou diferente de 1 |
| `no_status` | Resultado sem `status` |
| `invalid_json`, `not_object`, `too_deep` | JSON inválido (inclusive `NaN`, `Infinity` e inteiros gigantes), que não é objeto ou com mais de 64 níveis |
| `duplicate` | Conteúdo idêntico (SHA-256) a um arquivo já lido |
| `symlink`, `special`, `unreadable` | Link simbólico, FIFO ou dispositivo, ou arquivo que não pôde ser aberto |
| `too_large`, `depth`, `file_limit`, `entry_limit`, `total_limit` | Limites de tamanho, profundidade e quantidade |
| `budget`, `interrupted` | Tempo máximo atingido ou execução interrompida antes da leitura |

Arquivos sem a extensão `.json` são só contados. Arquivos em UTF-8, UTF-8 com BOM ou UTF-16 com BOM (o que o
redirecionamento `>` do Windows PowerShell 5 produz) são aceitos.

### Severidade dos achados

A severidade nunca é inventada. Quando a ferramenta de origem declara um nível, ele é mantido (`declared` no JSON).
Nos demais casos vale o mapeamento conservador abaixo (`mapped`), escolhido para não inflar o risco de algo que a
ferramenta só listou.

| Origem | Achado | Severidade |
| --- | --- | --- |
| ATROX Recon | Cada item de `findings` (DNS, RDAP, TLS, HTTP) | a declarada (`high`, `medium`, `low`, `info`); valor desconhecido vira informativa e gera observação |
| Metadata Extractor | Cada achado de cada arquivo | a declarada (`high`, `medium`, `low`) |
| Port Inventory | Porta aberta com ponto de atenção do catálogo | média (o ponto de atenção é a declaração da ferramenta) |
| Port Inventory | Porta aberta sem ponto de atenção | informativa |
| Network Mapper | Porta aberta em host da rede | informativa |
| Tech Fingerprint | Tecnologia com versão identificada | baixa |
| Tech Fingerprint | Página final em `http://` | baixa |
| URL Collector | Controle de versão, backup ou cópia, arquivo de configuração | média |
| URL Collector | Depuração, mapa de código-fonte, documentação de API, painel administrativo, envio de arquivos | baixa |
| URL Collector | Login, API, GraphQL ou motivo desconhecido | informativa |
| URL Collector | Parâmetro sensível (só o nome; o valor já vem como `***`) e URLs com credenciais removidas | baixa |
| ASN Explorer | Nenhum achado: só inventário | não se aplica |

As URLs do URL Collector vêm de listas e arquivos públicos: a ferramenta não acessa nenhuma delas, então a evidência
diz que a existência não foi verificada. Uma URL antiga da Wayback Machine pode não existir mais.

Achados iguais (mesma categoria, ativo, título e evidência) vindos de arquivos diferentes são unidos, com todas as
fontes; se as severidades divergirem, fica a maior. Ativos iguais também são unidos, com até 3 detalhes diferentes.

### Resultados antigos

A data de cada fonte é a de término (`finished_at`) registrada no JSON, ou a de início (`started_at`) na falta dela.
Fontes mais velhas que `--max-age-days` (padrão 30) ficam marcadas como **antigo** em todas as tabelas, nos achados e
nos campos do ATROX. JSON sem data ou com data no futuro (mais de um dia à frente) gera observação.

## Estrutura interna

```text
exposure-report/
├── atrox-tool.toml              manifesto lido pelo ATROX (9 parâmetros tipados, [output])
├── main.py                      ponto de entrada
├── exposure_report/
│   ├── domain/                  severidade, ativos, achados, fontes e motivos de descarte, inventário,
│   │                            frescor das datas, relatório, erros e texto seguro para terminal
│   ├── application/             opções e limites, contratos (typing.Protocol), carga segura do JSON,
│   │                            reconhecimento, consolidação, plano e ExposureReportService
│   ├── readers/                 um leitor por ferramenta (formato schema_version 1) e o registro deles
│   ├── infrastructure/          leitura da pasta e dos arquivos, gravação privada do Markdown, relógio
│   ├── rendering/               escape de Markdown, relatório Markdown, saída em texto e JSON, campos do ATROX
│   ├── cli/                     argumentos e fluxo da linha de comando
│   ├── composition.py           montagem das dependências
│   └── api.py                   API pública para uso em Python
└── tests/                       testes sem rede, com fixtures nos formatos reais das sete ferramentas
```

As camadas seguem a regra de dependência da Clean Architecture: `domain` não importa nada do projeto,
`application` depende só do domínio e de portas (`typing.Protocol`), e `readers`, `infrastructure` e `rendering`
ficam por fora. Para suportar uma nova ferramenta, basta um módulo em `readers/` e uma linha em `readers/registry.py`.

## Dependências

Nenhuma dependência de execução, só a biblioteca padrão (`json`, `os`, `stat`, `hashlib`, `ipaddress`,
`urllib.parse`, `re`). O ATROX executa ferramentas com o `python3` do sistema e não instala pacotes, por isso o
`requirements.txt` está vazio.

Para desenvolvimento: `pytest`, `ruff` e `mypy`, os mesmos do ambiente do workbench (`.venv`).

## Instalação

Não há instalação. Basta Python 3.11 ou superior:

```bash
python3 --version
python3 main.py --help
```

## Execução

Primeiro, salve o JSON de cada ferramenta em uma pasta:

```bash
mkdir -p ~/resultados/cliente-x
python3 ../../Recon/atrox-recon/main.py example.com --format=json --no-report > ~/resultados/cliente-x/recon.json
python3 ../../Recon/url-collector/main.py --input=urls.txt --domain=example.com --format=json > ~/resultados/cliente-x/urls.json
```

Depois, gere o relatório:

```bash
python3 main.py --input-dir PASTA [opções]
```

| Opção | Efeito |
| --- | --- |
| `--input-dir PASTA` | Obrigatória. Pasta com os `.json`; link simbólico é recusado |
| `--output-dir PASTA` | Cria nesta pasta `relatorio-exposicao-<data UTC>.md`, permissão `0600`; nunca sobrescreve |
| `--title TEXTO` | Título do relatório, até 120 caracteres, sem quebra de linha |
| `--min-severity NÍVEL` | `high`, `medium`, `low` ou `info` (padrão): achados abaixo saem das listas, não das contagens |
| `--max-age-days DIAS` | Idade a partir da qual um resultado é marcado como antigo, 1 a 3650 (padrão 30) |
| `--max-files N` | Máximo de arquivos JSON lidos, 1 a 500 (padrão 200) |
| `--max-depth N` | Níveis de subpasta percorridos, 0 a 10 (padrão 3) |
| `--plan` | Lista o que seria lido e gerado e sai, **sem abrir os JSON** e sem criar arquivo |
| `--format text\|json` | Saída padrão legível (padrão) ou JSON puro |
| `--version` | Mostra a versão e sai |

Códigos de saída: `0` relatório montado, completo ou parcial (algum limite atingido ou Markdown não gravado); `1`
nenhuma fonte reconhecida; `2` entrada inválida (pasta inexistente ou link simbólico, pasta de saída inválida ou dentro
da ferramenta, título inválido, valor fora da faixa); `3` interrompido (Ctrl+C ou SIGTERM), com o resultado parcial
e, com `--output-dir`, o Markdown do que foi lido.

### Limites

| Limite | Valor |
| --- | --- |
| Arquivos JSON lidos | 200 (até 500 com `--max-files`) |
| Subpastas | 3 níveis (até 10 com `--max-depth`) |
| Itens percorridos na pasta | 20.000 |
| Tamanho por arquivo | 8 MiB |
| Total lido | 256 MiB |
| Aninhamento do JSON | 64 níveis |
| Itens lidos por lista de cada JSON | 2.000 |
| Ativos no inventário | 5.000 |
| Achados | 2.000 |
| Relatório Markdown | 4 MiB, com aviso de corte no fim |
| Tempo de leitura | 240 s, abaixo dos 300 s do `host-safe` |
| Saída padrão | abaixo de 1 MiB (JSON lista até 400 ativos e 250 achados, com `unlisted_*`) |

## Exemplos de uso

```bash
python3 main.py --input-dir=~/resultados/cliente-x --plan
python3 main.py --input-dir=~/resultados/cliente-x --output-dir=~/relatorios
python3 main.py --input-dir=~/resultados/cliente-x --output-dir=~/relatorios --title="Cliente X, dezembro"
python3 main.py --input-dir=~/resultados/cliente-x --min-severity=medium --max-age-days=7
python3 main.py --input-dir=~/resultados/cliente-x --format=json > resumo.json
```

## Exemplo de saída

Execução real em 21/12/2026 sobre os JSON reais das sete ferramentas (Port Inventory contra servidores de teste no
loopback, Network Mapper em `127.0.0.0/29`, URL Collector e Metadata Extractor sobre arquivos de teste, ASN Explorer
em `AS3333`, Recon e Tech Fingerprint em `example.com`). O plano e parte das listas foram omitidos:

```text
Resumo
------
  Situação                concluído
  Fontes reconhecidas     7 (ATROX ASN Explorer (1), ATROX Metadata Extractor (1), ATROX Network Mapper (1), ATROX Port Inventory (1), ATROX Recon (1), ATROX Tech Fingerprint (1), ATROX URL Collector (1))
  Arquivos ignorados      nenhum
  Ativos                  44 (domínios e hosts 4, IPs 10, serviços 2, tecnologias 1, ASN 2, prefixos 14, URLs 8, documentos 3)
  Achados                 alta 4, média 11, baixa 10, informativa 1
  Resultados antigos      nenhum (limite de 30 dias)

Principais achados (até 20, severidade mínima informativa)
----------------------------------------------------------
  [alta] Coordenadas GPS | foto.jpg | F3
  [média] Porta 2375/tcp aberta: Docker API sem TLS | 127.0.0.1:2375/tcp | F5
  [média] URL de interesse: controle de versão possivelmente exposto | https://example.com/.git/config | F7
  [baixa] Parâmetro com valor sensível em URL: token | example.com | F7
  Achados são indícios para revisão, não vulnerabilidades confirmadas.
```

## Relatório Markdown

Com `--output-dir`, o relatório tem sete seções:

1. **Sumário executivo**: fontes, ativos por tipo, achados por severidade, resultados antigos e os cinco pontos que
   pedem revisão primeiro.
2. **Escopo e fontes**: pasta lida e limites; tabela com cada arquivo lido (`F1`, `F2`...), ferramenta, versão,
   alvo, situação e data da coleta; tabela dos arquivos ignorados com o motivo.
3. **Inventário de ativos**: uma tabela por tipo (domínios e hosts, IPs, portas e serviços, tecnologias, ASN,
   prefixos, URLs de interesse, documentos e o que revelam), com detalhe e fontes.
4. **Achados por severidade**: alta, média, baixa e informativa, cada um com ativo, categoria, severidade e sua base
   (declarada ou mapeada), fonte, evidência e recomendação curta.
5. **Seção por ferramenta**: alvo, situação, data, achados da fonte, destaques e observações da própria ferramenta.
6. **Limitações**, incluindo as observações da execução.
7. **Metodologia**.

### Texto não confiável

Todo texto que vem dos JSON (títulos, banners, nomes de arquivo, evidências, até o título informado) é tratado como
dado não confiável antes de entrar no Markdown:

| Ameaça | Tratamento |
| --- | --- |
| Caracteres de controle, sequências de terminal, quebra de linha, inversão de direção | Escapados como `\x1b`, `\u202e` |
| HTML (`<script>`, `<img onerror>`) | `<`, `>` e `&` viram `&lt;`, `&gt;` e `&amp;` |
| Link e imagem (`[x](url)`, `![x](url)`) | `[` e `]` escapados com barra invertida |
| Código, ênfase, riscado, fórmula (`` ` ``, `*`, `_`, `~`, `$`), título (`#`), tabela (`\|`) | Escapados com barra invertida |
| Lista ou título no início da linha (`- `, `1. `, `===`) | Primeiro caractere escapado |
| Link automático (`https://`, `www.`, e-mail, nome de domínio) | `://` vira `[:]//`, ponto entre letras vira `[.]` e `@` vira `[@]` |
| Valores já mascarados (`***`, `[REDACTED]`) | Continuam mascarados; o relatório nunca vê o valor original |

O resultado renderizado mostra o texto original, só que inerte: nenhum valor vira HTML, link clicável ou imagem. A saída
JSON mantém os valores sem o desarme de links, só com caracteres de controle escapados.

## Saída JSON

`--format=json` escreve um único objeto no stdout, com `schema_version` 1. Chaves e códigos são estáveis e em inglês.

| Chave | Conteúdo |
| --- | --- |
| `schema_version` | `1` |
| `tool` | `id`, `name` e `version` |
| `status` | `ok`, `partial` (limite atingido ou Markdown não gravado), `interrupted` ou `failed` (nenhuma fonte reconhecida) |
| `started_at`, `finished_at`, `duration_seconds` | Datas em UTC (ISO 8601) e duração |
| `plan` | `input_dir`, `output_dir`, `traffic` (`none`), `title`, `min_severity`, `max_age_days`, `limits`, `files` (até 200), `files_total`, `other_files`, `skipped` e `skipped_total` |
| `sources` | Por arquivo lido: `id` (`F1`...), `path`, `tool_id`, `tool_name`, `tool_version`, `schema_version`, `status`, `target`, `collected_at`, `stale`, `bytes` e `sha256` |
| `skipped`, `skipped_total` | Até 100 arquivos ignorados com `path`, `reason` e `detail`, e o total |
| `counts` | `sources`, `assets`, `assets_by_kind`, `findings`, `findings_by_severity`, `findings_listed`, `findings_below_min_severity` e `stale_sources` |
| `assets`, `unlisted_assets` | Até 400 ativos com `kind`, `value`, `details` e `sources` |
| `findings`, `unlisted_findings` | Até 250 achados na severidade mínima com `severity`, `severity_basis` (`declared` ou `mapped`), `category`, `asset`, `title`, `evidence`, `recommendation` e `sources` |
| `report` | `path`, `bytes` e `error`, ou `null` sem `--output-dir` |
| `observations` | Avisos em texto |

Valores de `kind`: `domain`, `address`, `service`, `technology`, `asn`, `prefix`, `url`, `document`. Valores de
`category`: `service`, `web`, `tls`, `dns`, `registration`, `technology`, `url`, `metadata`, `network`, `other`. Com
`--plan`, o objeto tem só `schema_version`, `tool` e `plan`.

## Testes

```bash
cd CyberSec/Reports/exposure-report
../../../.venv/bin/pytest
../../../.venv/bin/ruff check .
../../../.venv/bin/ruff format --check .
../../../.venv/bin/mypy
```

Uma fixture automática bloqueia qualquer conexão e o DNS. As fixtures (`tests/samples.py`) reproduzem os formatos
reais das sete ferramentas, com valores hostis em banner e título. Há testes de cada leitor, de JSON hostil (`NaN`,
inteiro gigante, 100 mil níveis de aninhamento, UTF-16), de reconhecimento e descarte, de link simbólico, FIFO,
profundidade, limites de arquivos, de bytes e de tempo, de arquivos repetidos, de datas antigas e futuras, de
interrupção com resultado parcial, do escape de Markdown e HTML no relatório renderizado, da gravação `0600` sem
sobrescrever e de um pior cenário que confere os limites de 1 MiB da saída, de 4 MiB do Markdown e de 64 KiB do
resultado do ATROX. `test_manifest.py` valida o manifesto com o leitor real do ATROX, confere se nenhuma flag seria
mascarada no histórico e se a versão do código, a do manifesto e a do CHANGELOG são iguais.

## Versionamento

A ferramenta segue o Versionamento Semântico, independente da versão do ATROX. As mudanças ficam no
[CHANGELOG.md](CHANGELOG.md) e as tags têm o formato `exposure-report/vX.Y.Z`.

| Mudança | Versão |
| --- | --- |
| Correção, texto de recomendação ou novo detalhe no inventário, sem mudar parâmetros nem o JSON | patch (`0.1.1`) |
| Nova ferramenta reconhecida, nova chave do JSON ou novo parâmetro, compatível com o uso anterior | minor (`0.2.0`) |
| Parâmetro renomeado ou removido, mudança no mapeamento de severidade ou mudança incompatível no JSON | major (a partir de `1.0.0`) |

Para lançar uma versão, altere a versão em `exposure_report/__init__.py` e em `atrox-tool.toml`, mova as entradas de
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
atrox run <id> --param input_dir=/caminho/resultados --param plan=true
atrox run <id> --param input_dir=/caminho/resultados --param output_dir=/caminho/relatorios
atrox run <id> --param input_dir=/caminho/resultados --param min_severity=medium --param title="Cliente X"
```

O `<id>` é o número do catálogo exibido por `atrox tools list`. O manifesto declara 9 parâmetros tipados (`input_dir`,
`output_dir`, `title`, `min_severity`, `max_age_days`, `max_files`, `max_depth`, `plan`, `output_format`), e a
interface gráfica monta o formulário a partir deles. `input_dir` e `output_dir` são do tipo `directory`: o ATROX exige
caminho absoluto e confere a existência no plano. O ATROX segue links nessa conferência, mas a ferramenta não: um link
simbólico termina com código 2.

Ao final da execução, o ATROX mostra os campos do resultado estruturado:

| Campo | Quando aparece |
| --- | --- |
| `Situação`, `Fontes reconhecidas`, `Ferramentas`, `Ativos`, `Achados por severidade`, `Severidade mínima`, `Resultados antigos`, `Tráfego` | Sempre |
| `Arquivos ignorados` | Quando algum arquivo foi ignorado, com a contagem por motivo |
| `Principais achados` | Até 10 achados na severidade mínima |
| `Relatório Markdown` | Com `output_dir`, quando o arquivo foi criado |
| `Observações` | Quando houver |

Cada campo tem no máximo 2000 caracteres. O arquivo de resultado só é escrito quando o ATROX define
`ATROX_RESULT_FILE`. Ele é aberto com `O_NOFOLLOW` e permissão `0600`. Uma falha ao escrevê-lo vira aviso no stderr e
não altera o código de saída. Com `plan`, nenhum resultado estruturado é gravado.

### API Python

```python
from pathlib import Path

from exposure_report.api import ReportOptions, Severity, create_report_service, render_markdown

service = create_report_service()
options = ReportOptions(input_dir=Path("/caminho/resultados"), min_severity=Severity.MEDIUM)
plan = service.plan(options)
report = service.build(options)

[(finding.severity.value, finding.title, finding.asset) for finding in report.visible_findings]
markdown = render_markdown(report)
```

- `build` devolve `ExposureReport` (dataclasses imutáveis), nunca texto. Opção ou pasta inválida levanta
  `InvalidInputError` (ou `InputDirectoryError` e `OutputDirectoryError`, que são subclasses); arquivos ruins viram
  `SkippedFile`, sem exceção.
- `plan` não abre nenhum JSON e serve para a tela de confirmação.
- Leitura da pasta, gravação do relatório, leitores de formato, renderizador e relógio são portas
  (`typing.Protocol`), então a GUI e os testes podem injetar outras.

## Limitações conhecidas

- O relatório só sabe o que as ferramentas registraram. Ele não confirma nada no alvo, não testa URL nem porta e não
  corrige um resultado errado da ferramenta de origem.
- Só o formato `schema_version` 1 de cada ferramenta é lido. Um formato novo precisa de um leitor novo.
- O JSON de plano do Tech Fingerprint e do ASN Explorer não traz `tool.id`; ele é reconhecido como plano pela forma
  (tem `plan` e não tem `status`).
- Achados com a mesma evidência são unidos; achados parecidos com textos diferentes (por exemplo, o mesmo serviço com
  banners diferentes em duas varreduras) aparecem separados.
- No Markdown, pontos entre letras viram `[.]` também em nomes de arquivo (`foto[.]jpg`), porque visualizadores com
  links automáticos transformam `main.py` ou `README.md` em links. O JSON mantém o nome original.
- Atalhos de emoji (`:nome:`) vindos dos JSON não são escapados; alguns visualizadores os mostram como figura.

## Considerações de segurança

- **Nenhum tráfego de rede.** A ferramenta só lê arquivos locais e grava, por opção, um Markdown local.
- Os JSON são dados não confiáveis: abertos com `O_NOFOLLOW` e `O_NONBLOCK`, conferidos como arquivo comum, lidos até
  8 MiB, recusados com `NaN`, `Infinity`, inteiros gigantes ou mais de 64 níveis, e nunca executados nem importados.
- Leitores tolerantes: campo com tipo errado é ignorado, nunca derruba a execução.
- O relatório é criado com `O_EXCL`, `O_NOFOLLOW` e `0600`, nunca sobrescreve, recusa pasta que seja link simbólico e
  recusa a pasta da própria ferramenta, para que nada gerado vá parar no repositório.
- Valores mascarados pelas ferramentas continuam mascarados; o relatório não tem acesso aos originais.
- O relatório reúne nomes de pessoas, caminhos internos e localização vindos dos metadados: guarde-o com o mesmo
  cuidado dos resultados originais.
- Sem `shell`, sem `subprocess`, sem `eval`. Argumentos validados (`argparse`, faixas, título sem controle).

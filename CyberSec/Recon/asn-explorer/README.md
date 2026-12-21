# ATROX ASN Explorer

Ferramenta 10 da lista OSINT do ATROX CyberSec Workbench. Analisa um sistema autônomo (ASN) a partir do número ou
de um endereço IP público: quem é o dono, em que registro ele está, se está anunciado no BGP, quais prefixos
anuncia e com quais redes se conecta. Tudo vem de fontes públicas: **o alvo nunca é contatado**.

| Campo | Valor |
| --- | --- |
| Identificador | `recon.asn_explorer` |
| Versão | 0.2.0 (alfa) |
| Categoria | `recon` (risco base médio) |
| Linguagem | Python 3.11 ou superior, somente biblioteca padrão |
| Ponto de entrada | `main.py` |
| Perfil sugerido | `host-safe` (sugestão; a aprovação é sempre humana) |
| Resultado estruturado | `[output] format = "json"` (campos na tela de resultado do ATROX) |

## Objetivos

- Responder "de quem é esta rede?" com dados de registro (RDAP) e de roteamento (BGP), lado a lado.
- Mostrar o tamanho real da superfície anunciada: quantos prefixos, quanto espaço IPv4 e IPv6, o que saiu do ar.
- Indicar o contato de abuso correto para reportar incidentes.
- Completar o ATROX Recon, que mostra só o ASN de cada IP, com a análise do ASN em si.

## Funcionalidades e tráfego de rede

| Etapa | Fonte | Tráfego | O que traz |
| --- | --- | --- | --- |
| Plano (`--plan`) | nenhuma | nenhum | As consultas que seriam feitas, e sai |
| Origem do IP (só com alvo IP) | RIPEstat `network-info` | passivo, terceiros | Prefixo anunciado que contém o IP e o ASN de origem |
| Diretório RDAP | IANA (`data.iana.org/rdap/asn.json`) | passivo, terceiros | Qual registro regional (RIR) responde por aquele ASN |
| Registro | RDAP do RIR (ou do registro nacional) | passivo, terceiros | Nome, organização, país, faixa, situação, datas, descrição e contato de abuso |
| Anúncio no BGP | RIPEstat `as-overview` | passivo, terceiros | Detentor e se o ASN está anunciado |
| Prefixos | RIPEstat `announced-prefixes` | passivo, terceiros | Prefixos IPv4 e IPv6 das últimas duas semanas |
| Vizinhos | RIPEstat `asn-neighbours` | passivo, terceiros | ASNs adjacentes nos caminhos BGP coletados pelo RIPE RIS |

"Passivo, terceiros" quer dizer que a consulta vai para um serviço público de registro ou de medição, nunca para a
rede do alvo. Esses serviços ficam sabendo qual ASN ou IP foi consultado. As consultas ao RIPEstat levam o
parâmetro `sourceapp=atrox-asn-explorer`, como o RIPE NCC pede a ferramentas automatizadas.

Com alvo IP, a ferramenta descobre o ASN de origem e segue com ele. Se o prefixo tiver mais de um ASN de origem
(MOAS), o primeiro é explorado e os demais aparecem em Observações. Um IP que não está anunciado no BGP termina
com a observação e código 1.

Redirecionamentos de RDAP são normais: o ARIN manda ASNs transferidos para outro RIR, o LACNIC manda ASNs
brasileiros para o NIC.br e a APNIC manda ASNs do Japão e da Coreia para o JPNIC e o KRNIC. Eles são seguidos até
3 vezes, somente para domínios de registros conhecidos (`iana.org`, `arin.net`, `ripe.net`, `apnic.net`,
`lacnic.net`, `afrinic.net`, `registro.br`). O nome do registro na saída é o de quem respondeu de fato.

## Estrutura interna

```text
asn-explorer/
├── atrox-tool.toml              manifesto lido pelo ATROX (7 parâmetros tipados, [output])
├── main.py                      ponto de entrada
├── asn_explorer/
│   ├── domain/                  ASN e faixas reservadas, alvo, registro, roteamento, resultado, erros
│   ├── application/             opções, portas, plano e ExplorerService
│   ├── infrastructure/          cliente HTTPS de JSON, RDAP (IANA e RIR), RIPEstat, relógio
│   ├── reports/                 saída em texto, JSON e campos de resultado do ATROX
│   ├── cli/                     argumentos e fluxo da linha de comando
│   ├── composition.py           montagem das dependências
│   └── api.py                   API pública para uso em Python
└── tests/                       174 testes, todos sem rede
```

As camadas seguem a regra de dependência da Clean Architecture: `domain` não importa nada do projeto,
`application` depende só do domínio e de portas (`typing.Protocol`), e a infraestrutura implementa essas portas.

## Dependências

Nenhuma dependência de execução. HTTPS, TLS e JSON usam somente a biblioteca padrão (`http.client`, `ssl`,
`json`, `ipaddress`). O ATROX executa ferramentas com o `python3` do sistema e não instala pacotes, por isso o
`requirements.txt` está vazio.

Para desenvolvimento: `pytest`, `ruff` e `mypy`, os mesmos do ambiente do workbench (`.venv`).

## Instalação

Não há instalação. Basta Python 3.11 ou superior:

```bash
python3 --version
python3 main.py --help
```

## Execução

```bash
python3 main.py ALVO [opções]
```

`ALVO` é um ASN ou um endereço IP público:

| Forma | Exemplo |
| --- | --- |
| ASN com prefixo | `AS13335`, `as13335`, `ASN13335` |
| Só o número | `13335` |
| Notação asdot (ASN de 32 bits) | `AS3.4` (igual a `AS196612`) |
| IPv4 ou IPv6 público | `1.1.1.1`, `2606:4700:4700::1111` |

São recusados, com a explicação, ASNs reservados, de documentação ou de uso privado (RFC 5398, 6793, 6996, 7300 e
7607), endereços privados, de loopback ou de link local, prefixos (`1.1.1.0/24`) e domínios. Para ver o ASN de cada
IP de um domínio, use o ATROX Recon.

| Opção | Efeito |
| --- | --- |
| `--plan` | Mostra as consultas planejadas e sai, **sem acessar a rede** |
| `--registry-only` | Consulta só o registro RDAP, sem o RIPEstat. Exige ASN como alvo |
| `--timeout SEGUNDOS` | Tempo máximo por consulta, 1 a 45 (padrão 20) |
| `--max-prefixes N` | Prefixos listados, 0 a 10000 (padrão 30). As contagens são sempre totais |
| `--max-neighbours N` | Vizinhos listados, 0 a 1000 (padrão 15) |
| `--format text\|json` | Saída padrão legível (padrão) ou JSON puro |
| `--version` | Mostra a versão e sai |

Códigos de saída: `0` dados obtidos, completos ou parciais; `1` nenhum dado obtido (rede, fonte fora do ar, IP sem
ASN de origem); `2` entrada inválida; `3` interrompido (Ctrl+C ou SIGTERM). Uma seção que falha não derruba as
outras: o erro aparece em Observações e a execução termina com `0` se alguma seção trouxe dados.

O tempo máximo vale por consulta. No pior caso são 6 consultas, então o limite de 45 segundos mantém a execução
abaixo dos 300 segundos do perfil `host-safe`.

## Exemplos de uso

```bash
python3 main.py AS13335 --plan
python3 main.py AS13335
python3 main.py 1.1.1.1 --max-prefixes=100
python3 main.py 28573 --registry-only
python3 main.py AS3333 --format=json --max-prefixes=10000 > as3333.json
```

## Exemplo de saída

Execução real de `python3 main.py AS3333 --max-prefixes=4 --max-neighbours=4` em 18/12/2026 (o plano impresso
antes do resultado foi omitido):

```text
Resumo
------
  Alvo                    AS3333
  ASN explorado           AS3333
  Duração                 8.17 s

Registro (RDAP)
---------------
  Registro regional       RIPE NCC
  Identificador           AS3333
  Nome                    RIPE-NCC-AS
  Organização             Reseaux IP Europeens Network Coordination Centre (RIPE NCC)
  Situação                active
  Registrado em           2002-08-13
  Última alteração        2026-12-07
  Contato de abuso        abuse@ripe.net
  Servidor WHOIS          whois.ripe.net

Anúncio no BGP (RIPEstat)
-------------------------
  Detentor                RIPE-NCC-AS Reseaux IP Europeens Network Coordination Centre (RIPE NCC)
  Anunciado no BGP        sim
  Bloco de origem         Assigned by RIPE NCC

Prefixos anunciados (8)
-----------------------
  Período                 2026-12-04T00:00:00 a 2026-12-18T00:00:00
  Prefixos                6 IPv4, 2 IPv6
  Espaço anunciado        4.608 endereços IPv4, 17 blocos IPv6 /48
    193.0.0.0/21
    193.0.10.0/23
    193.0.12.0/23
    193.0.18.0/23
    ... mais 4 (use --max-prefixes ou --format=json)

Vizinhos BGP (915)
------------------
  Posição                 48 à esquerda, 2 à direita, 865 incertos
    AS6939        à esquerda (provável trânsito ou par); força 25.992; pares RIS: 56.976 IPv4, 71.394 IPv6
    AS3320        à esquerda (provável trânsito ou par); força 18.486; pares RIS: 136.935 IPv4, 6.726 IPv6
    AS1103        à esquerda (provável trânsito ou par); força 16.416; pares RIS: 87.052 IPv4, 9.035 IPv6
    AS6762        à esquerda (provável trânsito ou par); força 9.749; pares RIS: 61.614 IPv4, 13.275 IPv6
    ... mais 911 (use --max-neighbours ou --format=json)
  Posição e força vêm dos caminhos BGP coletados pelo RIPE RIS: indício de relação, não contrato confirmado.

Fontes
------
  Diretório RDAP da IANA: https://data.iana.org/rdap/asn.json
  RDAP do registro regional (RIR): https://rdap.db.ripe.net/autnum/3333
  RIPEstat (RIPE NCC): https://stat.ripe.net/data/as-overview/data.json?resource=AS3333&sourceapp=atrox-asn-explorer
  RIPEstat (RIPE NCC): https://stat.ripe.net/data/announced-prefixes/data.json?resource=AS3333&sourceapp=atrox-asn-explorer
  RIPEstat (RIPE NCC): https://stat.ripe.net/data/asn-neighbours/data.json?resource=AS3333&sourceapp=atrox-asn-explorer
  Consultas somente a fontes públicas; o alvo não é contatado. Use em pesquisa legítima e autorizada.
```

## Saída JSON

`--format=json` escreve um único objeto no stdout, com `schema_version` 1:

| Chave | Conteúdo |
| --- | --- |
| `tool` | `id` e `version` da ferramenta |
| `target` | `kind` (`asn` ou `ip`), `value`, `asn` e `address` |
| `status` | `ok`, `partial` (alguma seção falhou) ou `failed` (nenhum dado) |
| `asn` | ASN explorado (o de origem, quando o alvo é IP) |
| `started_at`, `finished_at`, `duration_seconds` | Datas em UTC (ISO 8601) e duração |
| `plan` | Consultas planejadas, com seção, fonte, destino e classe de tráfego |
| `origin` | Só com alvo IP: `address`, `prefix` e `asns` |
| `registry` | `registry`, `rdap_url`, `handle`, `name`, `organization`, `description`, `country`, `asn_range`, `allocation`, `statuses`, `registered_at`, `last_changed_at`, `abuse_emails`, `whois_server` |
| `routing` | `holder`, `announced` e `block` |
| `prefixes` | `window` (`start`, `end` e `data_end`, o fim real dos dados), `total`, `ipv4`, `ipv6`, `ipv4_addresses`, `ipv6_slash48`, `withdrawn`, `discarded`, `truncated` e `listed` (até `--max-prefixes`) |
| `neighbours` | `window_end`, `total`, `counts` por posição, `discarded` e `listed` (até `--max-neighbours`) |
| `skipped`, `errors`, `notes`, `sources` | Seções não consultadas, erros por seção, observações e URLs consultadas |

Seções que falharam ou não foram consultadas valem `null`. Para exportar todos os prefixos, use
`--max-prefixes=10000`.

## Testes

```bash
cd CyberSec/Recon/asn-explorer
../../../.venv/bin/pytest
../../../.venv/bin/ruff check .
../../../.venv/bin/ruff format --check .
../../../.venv/bin/mypy
```

Todos os testes rodam sem rede: uma fixture automática bloqueia `connect`, `sendto`, `create_connection` e
`getaddrinfo`. O cliente HTTPS é testado com conexões simuladas (redirecionamentos confiáveis e recusados, laço de
redirecionamento, HTTP 404, 429 e 503, JSON inválido e profundo demais, resposta acima do limite, tempo esgotado,
falhas de TLS e de conexão). Os leitores de RDAP e do RIPEstat recebem documentos sintéticos, inclusive hostis
(caracteres de controle, entidades aninhadas e em excesso, e-mails inválidos, faixas trocadas). `test_manifest.py`
valida o manifesto com o leitor real do ATROX e confere se a versão do código, a do manifesto e a do CHANGELOG são
iguais. O CI do repositório roda essas mesmas verificações a cada push.

## Versionamento

A ferramenta segue o Versionamento Semântico, independente da versão do ATROX. As mudanças ficam no
[CHANGELOG.md](CHANGELOG.md) e as tags têm o formato `asn-explorer/vX.Y.Z`.

| Mudança | Versão |
| --- | --- |
| Correção sem mudar parâmetros nem o JSON | patch (`0.1.1`) |
| Fonte, seção, campo de resultado ou parâmetro novo, compatível com o uso anterior | minor (`0.2.0`) |
| Parâmetro renomeado ou removido, ou mudança incompatível no JSON (`schema_version`) | major (a partir de `1.0.0`) |

Para lançar uma versão, altere a versão em `asn_explorer/__init__.py` e em `atrox-tool.toml`, mova as entradas de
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
atrox run <id> --param target=AS13335 --param plan=true
atrox run <id> --param target=AS13335
atrox run <id> --param target=1.1.1.1 --param max_prefixes=100
atrox run <id> --param target=28573 --param registry_only=true
```

O `<id>` é o número do catálogo exibido por `atrox tools list`. O manifesto declara 7 parâmetros tipados
(`target`, `plan`, `registry_only`, `timeout`, `max_prefixes`, `max_neighbours`, `output_format`), e a interface
gráfica monta o formulário a partir deles.

Ao final da execução, o ATROX mostra os campos do resultado estruturado:

| Campo | Quando aparece |
| --- | --- |
| `Alvo` | Sempre |
| `Prefixo do IP`, `ASN de origem` | Alvo IP |
| `ASN` | Quando há ASN para explorar |
| `Nome`, `Organização`, `Descrição do registro`, `País`, `Registro regional`, `Registrado em`, `Última alteração`, `Contato de abuso` | Registro obtido, cada um quando informado |
| `Detentor (BGP)`, `Anunciado no BGP` | Anúncio obtido |
| `Prefixos anunciados`, `Espaço anunciado`, `Retirados no período`, `Prefixos` | Prefixos obtidos (`Prefixos` limitado por `max_prefixes`) |
| `Vizinhos BGP`, `Principais vizinhos` | Vizinhos obtidos (`Principais vizinhos` limitado por `max_neighbours`) |
| `Roteamento` | Com `registry_only` |
| `Situação` | Nenhum dado obtido |
| `Erros`, `Observações` | Quando houver |

O arquivo de resultado só é escrito quando o ATROX define `ATROX_RESULT_FILE`. Ele é aberto com `O_NOFOLLOW` e
permissão `0600`. Uma falha ao escrevê-lo vira aviso no stderr e não altera o código de saída.

### API Python

```python
from asn_explorer.api import ExplorerOptions, create_explorer_service, parse_target

service = create_explorer_service()
target = parse_target("AS13335")
options = ExplorerOptions(timeout=10.0)
plan = service.plan(target, options)
result = service.explore(target, options)

result.succeeded
result.registry.organization if result.registry else None
len(result.prefixes.prefixes) if result.prefixes else None
```

- `explore` devolve `ExplorationResult` (dataclasses imutáveis), nunca texto. Falha de uma fonte vira
  `result.errors`, não exceção.
- `plan` não acessa a rede e serve para a tela de confirmação.
- As fontes de registro e de roteamento e o relógio são portas (`typing.Protocol`), então a GUI e os testes podem
  injetar outras.

## Limitações conhecidas

- Os dados de roteamento vêm de uma única fonte, o RIPEstat, que depende dos coletores do RIPE RIS. Prefixos com
  visibilidade muito baixa são omitidos pela própria fonte.
- A posição dos vizinhos ("à esquerda", "à direita") é inferida dos caminhos BGP: indica provável trânsito ou
  cliente, mas não prova relação comercial. Muitos vizinhos aparecem como posição incerta.
- Vizinhos aparecem só pelo número do ASN, sem nome, para não multiplicar consultas.
- Quando o RIPEstat está atrasado, os dados param antes do fim do período pedido. A ferramenta mede ativos e retirados
  até o fim real dos dados e avisa em Observações; um ASN que retirou todos os prefixos nesse intervalo de atraso não
  é distinguível de um atraso da fonte.
- A APNIC e os registros nacionais da Ásia não informam a organização como entidade; nesses casos ela aparece como
  "não informada" e o texto livre do registro vai em "Descrição do registro".
- Sem WHOIS pela porta 43, sem IRR (objetos `route` e `aut-num` com política) e sem RPKI. São candidatos a versões
  futuras.
- Não aceita domínio nem prefixo como alvo.

## Considerações de segurança

- O alvo nunca é contatado: todo o tráfego vai para a IANA, os registros regionais e o RIPEstat.
- Nenhuma operação de rede acontece sem alvo. `--plan` mostra tudo antes.
- Somente HTTPS, com certificado TLS sempre validado; não há opção para desativar.
- Redirecionamentos só para domínios de registros conhecidos e no máximo 3; qualquer outro destino é recusado e
  vira erro da seção.
- Limites: tempo por consulta (que inclui a leitura), 1 MiB para RDAP e diretório, 256 KiB para consultas curtas e
  16 MiB para listas de prefixos e de vizinhos, 100 mil prefixos e 20 mil vizinhos lidos, 100 entidades RDAP
  percorridas até 3 níveis.
- Todo texto externo tem caracteres de controle escapados antes de ir para o terminal, o JSON ou o ATROX.
- Dados pessoais: a ferramenta não extrai nomes de pessoas físicas do RDAP (contatos técnicos e administrativos).
  Mostra só a organização registrante e o e-mail do contato de abuso, que é publicado para essa finalidade.
- `User-Agent` somente em ASCII, para não ser recusado por firewalls de aplicação das fontes.
- Sem `shell`, sem `subprocess`, sem `eval`. Argumentos validados (`argparse`, `ipaddress`, faixas).

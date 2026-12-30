# ATROX Port Inventory

Ferramenta 11 da lista OSINT do ATROX CyberSec Workbench. Faz o inventário de portas TCP abertas em laboratório e em
redes próprias: o que está aberto em cada host, qual serviço costuma usar aquela porta e o que merece atenção.
Diferente das outras ferramentas de Recon, ela **contata o alvo diretamente**; por isso só aceita redes privadas por
padrão.

| Campo | Valor |
| --- | --- |
| Identificador | `recon.port_inventory` |
| Versão | 0.1.1 (alfa) |
| Categoria | `recon` (risco base médio) |
| Linguagem | Python 3.11 ou superior, somente biblioteca padrão |
| Ponto de entrada | `main.py` |
| Perfil sugerido | `host-safe` (sugestão; a aprovação é sempre humana) |
| Resultado estruturado | `[output] format = "json"` (campos na tela de resultado do ATROX) |

## Objetivos

- Responder "o que está escutando nesta máquina ou nesta rede?" sem root e sem instalar nada.
- Mostrar antes, com `--plan`, quantas conexões serão feitas, em que ritmo e por quanto tempo.
- Impedir por construção o uso acidental contra redes de terceiros.
- Apontar serviços que costumam dar problema quando ficam expostos, como Redis, Docker sem TLS e Telnet.

## Funcionalidades e tráfego de rede

| Etapa | Tráfego | O que faz |
| --- | --- | --- |
| Plano (`--plan`) | nenhum | Valida o alvo e mostra hosts, portas, taxa e duração estimada |
| Resolução do nome | DNS do sistema, uma vez | Só quando o alvo é um nome de host |
| Conexão em cada porta | **ativo, direto no alvo** | Conexão TCP completa, encerrada em seguida; nenhum dado é enviado |
| Banner (`--banner`) | **ativo, direto no alvo** | Lê até 256 bytes que o serviço enviar sozinho ao aceitar a conexão |

Conexões TCP completas ficam registradas nos logs dos serviços. Isso é proposital: a ferramenta não tenta se esconder.

### Escopo permitido

| Alvo | Comportamento |
| --- | --- |
| `127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `::1`, `fc00::/7` | Aceito |
| Um endereço público | Recusado, a não ser com `--authorized-public`; no máximo 20 conexões por segundo |
| Rede pública (qualquer tamanho) | Sempre recusada |
| Metadados de nuvem, inclusive os que ficam em faixa privada ou pública (`169.254.169.254`, `fd00:ec2::/32`, `fd20:ce::254`, `100.100.100.200`, `168.63.129.16`) | Sempre recusado, inclusive em rede que os contenha |
| Link local, CGNAT (`100.64.0.0/10`), multicast, `0.0.0.0` e outros especiais | Sempre recusado |
| Nome de host | Resolvido uma vez; o endereço obtido passa por estas mesmas regras antes de qualquer conexão |

`--authorized-public` é uma declaração de quem executa, não uma verificação: a ferramenta não tem como conferir se a
autorização existe.

## Estrutura interna

```text
port-inventory/
├── atrox-tool.toml              manifesto lido pelo ATROX (9 parâmetros tipados, [output])
├── main.py                      ponto de entrada
├── port_inventory/
│   ├── domain/                  escopo, alvo, portas, serviços, resultado, erros
│   ├── application/             opções e limites, portas, plano e InventoryService
│   ├── infrastructure/          conexão TCP, varredura com taxa, DNS do sistema, catálogo, relógio
│   ├── reports/                 saída em texto, JSON e campos de resultado do ATROX
│   ├── cli/                     argumentos e fluxo da linha de comando
│   ├── data/services.toml       catálogo com 91 portas, serviço, conjunto e ponto de atenção
│   ├── composition.py           montagem das dependências
│   └── api.py                   API pública para uso em Python
└── tests/                       135 testes, sem rede externa
```

As camadas seguem a regra de dependência da Clean Architecture: `domain` não importa nada do projeto,
`application` depende só do domínio e de portas (`typing.Protocol`), e a infraestrutura implementa essas portas.

## Dependências

Nenhuma dependência de execução, só a biblioteca padrão (`socket`, `threading`, `ipaddress`, `tomllib`). O ATROX
executa ferramentas com o `python3` do sistema e não instala pacotes, por isso o `requirements.txt` está vazio. O
`nmap` não é necessário nem usado.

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

`ALVO` é um IP (`192.168.1.10`, `::1`), uma rede privada de até 256 endereços (`192.168.1.0/24`, `fd00::/120`) ou um
nome de host (`servidor.lab`). São recusados URLs, endereços com zona (`fe80::1%eth0`) e formas numéricas ambíguas
(`0x7f.1`, `2130706433`).

| Opção | Efeito |
| --- | --- |
| `--plan` | Mostra o que seria testado e sai, **sem acessar a rede** |
| `--port-set CONJUNTO` | `common` (padrão, 91 portas do catálogo), `web`, `database`, `remote` ou `system` (1 a 1024) |
| `--ports LISTA` | Portas e faixas, como `22,80,8000-8100`; substitui `--port-set` |
| `--rate N` | Conexões por segundo, 1 a 500 (padrão 100) |
| `--timeout-ms MS` | Espera por conexão, 100 a 2000 (padrão 1000) |
| `--banner` | Lê o que o serviço enviar sozinho ao conectar |
| `--authorized-public` | Declara autorização por escrito para testar um endereço público |
| `--format text\|json` | Saída padrão legível (padrão) ou JSON puro |
| `--version` | Mostra a versão e sai |

Códigos de saída: `0` inventário feito, completo ou parcial por tempo; `1` nenhuma porta testada com sucesso (nome não
resolvido ou falha local); `2` entrada inválida ou fora do escopo; `3` interrompido (Ctrl+C ou SIGTERM), com o
resultado parcial. Não encontrar porta aberta é um resultado válido e termina com `0`.

## Exemplos de uso

```bash
python3 main.py 192.168.1.10 --plan
python3 main.py 192.168.1.10 --banner
python3 main.py 192.168.1.0/24 --port-set=web
python3 main.py localhost --ports=1-30000 --rate=500
python3 main.py servidor.lab --port-set=database --format=json > servidor.json
```

## Exemplo de saída

Execução real de `python3 main.py localhost --banner` em 18/12/2026, com três servidores de teste abertos na própria
máquina (o plano impresso antes do resultado foi omitido):

```text
Resumo
------
  Alvo                    localhost
  Escopo                  laboratório ou rede privada
  Situação                concluído
  Hosts que responderam   1 de 1
  Portas abertas          3
  Conexões testadas       91 de 91
  Duração                 1.68 s

Host 127.0.0.1 (3 aberta(s))
----------------------------
  2222   SSH alternativo
         banner: SSH-2.0-OpenSSH_9.9 laboratorio
  6379   Redis
  8080   HTTP alternativo ou proxy
  Fechadas: 88; sem resposta: 0; inalcançáveis: 0

Pontos de atenção
-----------------
  127.0.0.1:6379 Redis: costuma vir sem autenticação por padrão: confira o acesso
  O serviço é o mais comum naquela porta, não uma identificação confirmada.

Observações
-----------
  localhost resolvido para 127.0.0.1; não testados: ::1
```

## Saída JSON

`--format=json` escreve um único objeto no stdout, com `schema_version` 1:

| Chave | Conteúdo |
| --- | --- |
| `tool` | `id` e `version` da ferramenta |
| `target` | `kind` (`address`, `network` ou `hostname`), `value` e `address` |
| `plan` | `scope`, `traffic`, `method`, `hosts`, `ports`, `port_count`, `ports_origin`, `connections`, `rate_per_second`, `workers`, `timeout_ms`, `banner`, `estimated_seconds` e `notes` |
| `status` | `ok`, `partial` (o tempo acabou), `interrupted` ou `failed` |
| `started_at`, `finished_at`, `duration_seconds` | Datas em UTC (ISO 8601) e duração |
| `connections` | `planned`, `tested` e `untested` |
| `open_ports`, `unlisted_open_ports` | Total de portas abertas e quantas passaram do limite de listagem (1000) |
| `silent_hosts` | Hosts sem nenhuma porta aberta nem fechada |
| `hosts` | Só os que responderam: `address`, `open` (`port`, `service`, `attention`, `banner`), `closed`, `filtered`, `unreachable` e `failed` |
| `observations` | Avisos e erros em texto |

Com `--plan`, o objeto tem só `schema_version`, `tool`, `target` e `plan`.

## Testes

```bash
cd CyberSec/Recon/port-inventory
../../../.venv/bin/pytest
../../../.venv/bin/ruff check .
../../../.venv/bin/ruff format --check .
../../../.venv/bin/mypy
```

Uma fixture automática bloqueia conexões para fora de `127.0.0.1` e `::1` e bloqueia o DNS. O detector de portas é
testado com servidores reais no loopback (aberta, fechada, com banner, muda) e com erros de rede simulados. Há testes
de taxa, simultaneidade, orçamento de tempo e interrupção, e um que envia SIGTERM a um processo real e confere o
resultado parcial. `test_manifest.py` valida o manifesto com o leitor real do ATROX e confere se a versão do código,
a do manifesto e a do CHANGELOG são iguais. O CI do repositório roda essas mesmas verificações a cada push.

## Versionamento

A ferramenta segue o Versionamento Semântico, independente da versão do ATROX. As mudanças ficam no
[CHANGELOG.md](CHANGELOG.md) e as tags têm o formato `port-inventory/vX.Y.Z`.

| Mudança | Versão |
| --- | --- |
| Correção ou serviço novo no catálogo, sem mudar parâmetros nem o JSON | patch (`0.1.1`) |
| Conjunto, campo de resultado ou parâmetro novo, compatível com o uso anterior | minor (`0.2.0`) |
| Parâmetro renomeado ou removido, ou mudança incompatível no JSON (`schema_version`) | major (a partir de `1.0.0`) |

Para lançar uma versão, altere a versão em `port_inventory/__init__.py` e em `atrox-tool.toml`, mova as entradas de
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
atrox run <id> --param target=192.168.1.10 --param plan=true
atrox run <id> --param target=192.168.1.10 --param banner=true
atrox run <id> --param target=192.168.1.0/24 --param port_set=web
```

O `<id>` é o número do catálogo exibido por `atrox tools list`. O manifesto declara 9 parâmetros tipados (`target`,
`plan`, `port_set`, `ports`, `rate`, `timeout_ms`, `banner`, `authorized_public`, `output_format`), e a interface
gráfica monta o formulário a partir deles.

Ao final da execução, o ATROX mostra os campos do resultado estruturado:

| Campo | Quando aparece |
| --- | --- |
| `Alvo`, `Escopo`, `Situação`, `Hosts que responderam`, `Conexões testadas`, `Portas abertas` | Sempre |
| `Abertas` | Quando há porta aberta |
| `Pontos de atenção` | Quando uma porta aberta tem alerta no catálogo |
| `Banners` | Com `banner`, quando algum serviço enviou texto |
| `Observações` | Quando houver |

Cada campo tem no máximo 2000 caracteres; a lista completa está na saída da execução. O arquivo de resultado só é
escrito quando o ATROX define `ATROX_RESULT_FILE`. Ele é aberto com `O_NOFOLLOW` e permissão `0600`. Uma falha ao
escrevê-lo vira aviso no stderr e não altera o código de saída.

### API Python

```python
from port_inventory.api import InventoryOptions, PortSet, create_inventory_service

service = create_inventory_service()
options = InventoryOptions(port_set=PortSet.WEB, banner=True)
plan = service.plan("192.168.1.10", options)
result = service.inventory("192.168.1.10", options)

result.succeeded
[(host.address, item.port) for host in result.hosts for item in host.open_ports]
```

- `inventory` devolve `InventoryResult` (dataclasses imutáveis), nunca texto. Alvo inválido ou fora do escopo levanta
  `InvalidTargetError` ou `OutOfScopeError`; nome não resolvido vira `result.errors`.
- `plan` não acessa a rede e serve para a tela de confirmação.
- A varredura, a resolução de nomes e o relógio são portas (`typing.Protocol`), então a GUI e os testes podem injetar
  outras.

## Limitações conhecidas

- Só TCP. Serviços UDP (DNS, SNMP, DHCP, mDNS) não aparecem.
- O serviço é deduzido pelo número da porta. Um SSH na porta 80 aparece como HTTP; o banner ajuda a perceber.
- Só aparece o banner de protocolos em que o servidor fala primeiro (SSH, FTP, SMTP, MySQL). HTTP e TLS ficam sem
  banner, porque a ferramenta não envia nada.
- "Sem resposta" não distingue um firewall que descarta de um host desligado ou de um pacote perdido. Não há nova
  tentativa.
- Um host que não responde em nenhuma porta testada não aparece na lista. Isso não prova que ele não existe.
- De um nome de host é testado um único endereço, com preferência por IPv4. Os outros são citados em Observações.
- Uma execução vai até 30 mil conexões e 270 segundos. Redes maiores que 256 endereços precisam ser divididas.

## Considerações de segurança

- **Tráfego ativo.** Use somente em equipamentos próprios ou com autorização por escrito. Testar portas de terceiros
  sem autorização pode violar a lei e o contrato do provedor.
- O escopo é uma lista do que é permitido, não do que é proibido, e é conferido no endereço final, o que cobre nomes
  que apontam para fora da rede privada e IPv4 embutido em IPv6.
- O nome é resolvido uma única vez e a conexão usa o endereço já conferido, o que evita troca de DNS no meio.
- Sem varredura SYN ou furtiva, sem falsificação de origem, sem tentativa de senha e sem envio de dados.
- Limites: 500 conexões por segundo (20 em endereço público), 128 simultâneas, 2 segundos por conexão, 30 mil
  conexões e 270 segundos por execução, abaixo dos 300 segundos do perfil `host-safe`.
- As portas são testadas alternando os hosts, para não concentrar as conexões em uma máquina só.
- Banners são texto não confiável: 256 bytes lidos, só a primeira linha, 160 caracteres, controles escapados.
- O resultado descreve a superfície de ataque da sua rede. Trate arquivos exportados como informação interna.
- Sem `shell`, sem `subprocess`, sem `eval`. Argumentos validados (`argparse`, `ipaddress`, faixas).

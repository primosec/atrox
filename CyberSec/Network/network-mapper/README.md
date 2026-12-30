# ATROX Network Mapper

Ferramenta 12 da lista OSINT do ATROX CyberSec Workbench ("Mapeamento de redes autorizadas"). Responde **quem está
ativo nesta rede privada e o que é cada um**: endereço, como o host foi detectado, MAC, fabricante ou tipo, nome
reverso opcional e marcadores de gateway padrão e deste computador, sem root. Como o Port Inventory, ela **contata
os hosts diretamente**; por isso só aceita redes privadas e o próprio computador, sem nenhuma opção para endereço
público.

| Campo | Valor |
| --- | --- |
| Identificador | `network.network_mapper` |
| Versão | 0.1.1 (alfa) |
| Categoria | `network` (risco base médio) |
| Linguagem | Python 3.11 ou superior, somente biblioteca padrão |
| Ponto de entrada | `main.py` |
| Perfil sugerido | `host-safe` (sugestão; a aprovação é sempre humana) |
| Resultado estruturado | `[output] format = "json"` (campos na tela de resultado do ATROX) |

## Objetivos

- Responder "quem está ligado na minha rede e o que é cada coisa?" sem root, sem `nmap` e sem instalar nada.
- Descobrir sozinha, com `--local`, a rede privada deste computador, sem enviar nenhum pacote para isso.
- Mostrar antes, com `--plan`, quantas conexões serão feitas, em que ritmo e por quanto tempo.
- Impedir por construção o uso contra redes de terceiros.
- Gerar um JSON estável (`schema_version` 1) para outras ferramentas, como o futuro Exposure Report.

## Funcionalidades e tráfego de rede

| Etapa | Tráfego | O que faz |
| --- | --- | --- |
| Plano (`--plan`) | nenhum | Valida o alvo e mostra hosts, portas, taxa e duração estimada |
| Rede local (`--local`) | nenhum | Lê `/proc/net/route` e `/proc/net/fib_trie` e usa `connect` em socket UDP, que só consulta a tabela de rotas |
| Descoberta | **ativo, direto nos hosts** | Conexão TCP completa a 7 portas de cada host, encerrada em seguida; nenhum dado é enviado |
| Cache ARP | nenhum | Lê `/proc/net/arp` depois das conexões |
| Nomes (`--names`) | **DNS do sistema** | Pede o nome reverso (PTR) de cada host ativo ao resolvedor do sistema |

As conexões TCP ficam registradas nos logs e podem gerar alertas. Isso é proposital: a ferramenta não tenta se
esconder.

### Portas de descoberta

Conjunto fixo e pequeno, escolhido para provocar resposta dos equipamentos mais comuns em rede doméstica e de
laboratório:

| Porta | Serviço provável | Quem costuma responder |
| --- | --- | --- |
| 22 | SSH | Servidores Linux, roteadores, NAS, Raspberry Pi |
| 53 | DNS | Roteadores e servidores DNS |
| 80 | HTTP | Roteadores, impressoras, câmeras, painéis |
| 135 | RPC do Windows | Computadores Windows |
| 443 | HTTPS | Roteadores, painéis, servidores |
| 445 | SMB | Windows, NAS, Samba |
| 8080 | HTTP alternativo | Painéis e serviços de desenvolvimento |

### Como um host conta como ativo

| Evidência | Significado |
| --- | --- |
| `TCP aberta` | Alguma porta aceitou a conexão. Prova que o host existe e mostra um serviço |
| `TCP recusada` | O host respondeu recusando a conexão. Também prova que ele existe |
| `ARP` | O host está no cache ARP do Linux (entrada completa) dentro do alvo, mesmo sem resposta TCP |
| tempo esgotado em todas | Não prova nada: o host pode estar desligado ou com firewall que descarta tudo |

O cache ARP é lido **depois** das conexões de propósito: cada tentativa faz o Linux perguntar por ARP quem tem aquele
endereço, então um host com firewall que descarta TCP ainda aparece pelo ARP, desde que esteja no mesmo segmento de
rede. Hosts atrás de um roteador não aparecem no ARP.

### Identificação

- **MAC**: do cache ARP (só entradas completas, flag `0x2`, Ethernet).
- **Fabricante**: tabela curada com 41 prefixos em `network_mapper/data/vendors.toml`, só com prefixos conferidos:
  virtualização (QEMU/KVM `52:54:00`, VirtualBox `08:00:27`, VMware, Hyper-V, Xen, Parallels), Docker (`02:42`),
  Raspberry Pi, fabricantes de equipamentos de rede (Cisco, Juniper, Aruba, Fortinet, MikroTik, Ubiquiti, Netgear,
  TP-Link, Huawei), armazenamento (Synology, QNAP) e o chip Wi-Fi Espressif, comum em IoT. A tabela é pequena de
  propósito: um fabricante errado engana mais do que um fabricante ausente.
- **MAC administrado localmente** (segundo bit do primeiro byte) sem prefixo conhecido aparece como "endereço
  aleatório ou virtual": celulares com MAC aleatório, máquinas virtuais e contêineres.
- **Marcadores**: "este computador" (endereços locais de `/proc/net/fib_trie` e `/proc/net/if_inet6`) e "gateway
  padrão" (rotas padrão de `/proc/net/route`).
- **Nome**: só com `--names`, pelo resolvedor do sistema, no máximo 10 segundos no total para todas as consultas.

### Escopo permitido

| Alvo | Comportamento |
| --- | --- |
| `127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `::1`, `fc00::/7` | Aceito |
| Rede de até /22 em IPv4 (1022 hosts) ou até 256 endereços em IPv6 (/120) | Aceita, se inteira dentro do escopo |
| Endereço ou rede pública | Sempre recusado, sem opção para liberar |
| Metadados de nuvem, inclusive os que ficam em faixa privada ou pública (`169.254.169.254`, `fd00:ec2::/32`, `fd20:ce::254`, `100.100.100.200`, `168.63.129.16`) | Sempre recusado, inclusive em rede que os contenha |
| Link local, CGNAT (`100.64.0.0/10`), multicast, `0.0.0.0` e outros especiais | Sempre recusado |
| IPv4 embutido em IPv6 (`::ffff:192.168.1.0/120`) | Convertido para IPv4 (`192.168.1.0/24`) antes da regra |
| Nome de host | Recusado: informe o endereço ou a rede |

### Como o `--local` escolhe a rede

1. Lê as rotas de `/proc/net/route`. A rota padrão de menor métrica define a interface principal.
2. Abre um socket UDP e chama `connect` com o gateway: isso só consulta a tabela de rotas do kernel, não envia
   nenhum pacote, e revela qual endereço deste computador sai por ali.
3. Mapeia as redes privadas conectadas diretamente a essa interface. Uma rede maior que /22 é reduzida à /24 em que
   este computador está, com observação.
4. As outras redes conectadas (outra placa, `docker0`, pontes de contêiner) são listadas nas observações para que
   você as informe como alvo, se quiser.
5. Sem rota padrão, usa a única rede privada conectada; havendo mais de uma, pede que você escolha.

Em sistemas sem `/proc/net` (Windows, macOS), `--local` termina com código 2 e explica que não está disponível. A
descoberta por TCP continua funcionando com um alvo explícito, só sem ARP e sem marcadores.

## Estrutura interna

```text
network-mapper/
├── atrox-tool.toml              manifesto lido pelo ATROX (7 parâmetros tipados, [output])
├── main.py                      ponto de entrada
├── network_mapper/
│   ├── domain/                  escopo, alvo, rede local, MAC e fabricantes, portas, resultado, erros
│   ├── application/             opções e limites, plano, montagem dos hosts e NetworkMapService
│   ├── infrastructure/          conexão TCP, varredura com taxa, leitura de /proc, PTR, tabela, relógio
│   ├── reports/                 saída em texto, JSON e campos de resultado do ATROX
│   ├── cli/                     argumentos e fluxo da linha de comando
│   ├── data/vendors.toml        tabela curada de 41 prefixos de MAC
│   ├── composition.py           montagem das dependências
│   └── api.py                   API pública para uso em Python
└── tests/                       163 testes, sem rede externa
```

As camadas seguem a regra de dependência da Clean Architecture: `domain` não importa nada do projeto,
`application` depende só do domínio e de portas (`typing.Protocol`), e a infraestrutura implementa essas portas.
A ferramenta não importa nada do ATROX nem de outras ferramentas.

## Dependências

Nenhuma dependência de execução, só a biblioteca padrão (`socket`, `threading`, `ipaddress`, `tomllib`). O ATROX
executa ferramentas com o `python3` do sistema e não instala pacotes, por isso o `requirements.txt` está vazio.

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
python3 main.py --local [opções]
```

`ALVO` é uma rede privada (`192.168.1.0/24`, `10.0.0.0/22`, `fd00::/120`) ou um IP privado (`192.168.1.10`). São
recusados nomes de host, endereços com zona (`fe80::1%eth0`) e formas numéricas ambíguas (`127.1`, `2130706433`).

| Opção | Efeito |
| --- | --- |
| `--local` | Mapeia a rede privada da rota padrão deste computador (Linux) |
| `--plan` | Mostra o que seria testado e sai, **sem acessar a rede** |
| `--rate N` | Conexões por segundo, 1 a 500 (padrão 100) |
| `--timeout-ms MS` | Espera por conexão, 100 a 2000 (padrão 1000) |
| `--names` | Consulta o nome reverso (PTR) dos hosts ativos no DNS configurado no sistema |
| `--format text\|json` | Saída padrão legível (padrão) ou JSON puro |
| `--version` | Mostra a versão e sai |

Códigos de saída: `0` mapa feito, completo ou parcial por tempo, mesmo sem nenhum host ativo; `1` nenhuma conexão
feita com sucesso (falha local de rede); `2` entrada inválida, fora do escopo, plano que não cabe no tempo ou
`--local` indisponível; `3` interrompido (Ctrl+C ou SIGTERM), com o resultado parcial.

## Exemplos de uso

```bash
python3 main.py --local --plan
python3 main.py --local
python3 main.py 192.168.1.0/24 --names
python3 main.py 10.0.0.0/22 --rate=200 --timeout-ms=500
python3 main.py 192.168.1.0/24 --format=json > rede.json
```

## Exemplo de saída

Execução real de `python3 main.py 127.0.0.0/29 --rate=200 --timeout-ms=500` em 21/12/2026, com um servidor de teste
escutando em `127.0.0.2:8080`. No Linux todo endereço `127.x` responde localmente, por isso os seis aparecem. O plano
impresso antes do resultado e as linhas com o gateway da máquina de teste foram omitidos:

```text
Resumo
------
  Alvo                    127.0.0.0/29
  Redes                   127.0.0.0/29
  Situação                concluído
  Hosts ativos            6 de 6
  Conexões testadas       42 de 42
  Este computador         127.0.0.1
  Cache ARP               lido
  Duração                 0.21 s

Hosts ativos
------------
  Endereço   Detecção         MAC  Fabricante ou tipo  Nome  Marcadores
  127.0.0.1  TCP recusada     -    -                   -     este computador
  127.0.0.2  TCP aberta 8080  -    -                   -     -
  127.0.0.3  TCP recusada     -    -                   -     -
  127.0.0.4  TCP recusada     -    -                   -     -
  127.0.0.5  TCP recusada     -    -                   -     -
  127.0.0.6  TCP recusada     -    -                   -     -
  Ativo quer dizer que o host respondeu (TCP) ou está no cache ARP; silêncio não prova que o endereço está livre.

Mapa
----
  Rede 127.0.0.0/29 (6 ativo(s))
    +-- 127.0.0.1       [este computador]
    +-- 127.0.0.2       serviços: HTTP alternativo
    +-- 127.0.0.3
    +-- 127.0.0.4
    +-- 127.0.0.5
    +-- 127.0.0.6
```

Em uma rede doméstica, a tabela ganha MAC e fabricante (pelo ARP), e o mapa começa pelo gateway padrão, por exemplo
`+-- 192.168.1.1     [gateway padrão] TP-Link (fabricante de equipamentos de rede); serviços: DNS, HTTP`.

## Saída JSON

`--format=json` escreve um único objeto no stdout, com `schema_version` 1. Mudança incompatível nesse formato só
acontece com nova `schema_version`.

| Chave | Conteúdo |
| --- | --- |
| `schema_version` | `1` |
| `tool` | `id` e `version` da ferramenta |
| `target` | `kind` (`address`, `network` ou `local`), `value` e `networks` (lista de redes mapeadas) |
| `plan` | `scope`, `traffic`, `method` (`tcp-connect+arp-cache`), `networks`, `hosts`, `ports`, `connections`, `rate_per_second`, `workers`, `timeout_ms`, `names`, `budget_seconds`, `estimated_seconds` (`minimum`, `maximum`) e `notes` |
| `status` | `ok`, `partial` (o tempo acabou), `interrupted` ou `failed` |
| `started_at`, `finished_at`, `duration_seconds` | Datas em UTC (ISO 8601) e duração |
| `connections` | `planned`, `tested`, `untested` e `failed` |
| `environment` | `arp_cache` (lido ou não), `default_gateways` e `this_computer` (endereços locais dentro do alvo) |
| `active_hosts`, `only_arp_hosts` | Total de hosts ativos e quantos só pelo ARP |
| `hosts` | Só os ativos, em ordem de endereço; ver abaixo |
| `observations` | Avisos, notas e erros em texto |

Cada item de `hosts`:

| Chave | Conteúdo |
| --- | --- |
| `address` | Endereço IP |
| `evidence` | `open_ports` e `refused_ports` (listas de portas) e `arp` (booleano) |
| `services` | Serviço provável de cada porta aberta |
| `mac`, `mac_kind` | MAC em minúsculas e `universal`, `local` ou `group`; `null` sem ARP |
| `vendor`, `device_kind` | Nome e tipo da tabela (`virtual`, `container`, `single-board`, `network`, `storage`, `iot`); `null` fora da tabela |
| `hardware_label` | O mesmo texto da coluna "Fabricante ou tipo" |
| `name` | Nome reverso ou `null` |
| `markers` | Lista com `this-computer` e ou `default-gateway` |

Com `--plan`, o objeto tem só `schema_version`, `tool`, `target` e `plan`.

## Testes

```bash
cd CyberSec/Network/network-mapper
../../../.venv/bin/pytest
../../../.venv/bin/ruff check .
../../../.venv/bin/ruff format --check .
../../../.venv/bin/mypy
```

Uma fixture automática bloqueia conexões para fora de `127.0.0.0/8` e `::1` e bloqueia o DNS e o PTR. A leitura de
`/proc` é testada com textos de exemplo (rotas em hexadecimal, `fib_trie`, `if_inet6` e `arp`, com linhas
inválidas). A detecção é testada com servidores reais no loopback e com erros de rede simulados. Há testes de taxa,
simultaneidade, orçamento de tempo, interrupção, limite de saída do ATROX e um que envia SIGTERM a um processo real e
confere o resultado parcial. `test_manifest.py` valida o manifesto com o leitor real do ATROX e confere se as versões
do código, do manifesto e do CHANGELOG são iguais.

## Versionamento

A ferramenta segue o Versionamento Semântico, independente da versão do ATROX. As mudanças ficam no
[CHANGELOG.md](CHANGELOG.md) e as tags têm o formato `network-mapper/vX.Y.Z`.

| Mudança | Versão |
| --- | --- |
| Correção ou prefixo novo na tabela de fabricantes, sem mudar parâmetros nem o JSON | patch (`0.1.1`) |
| Campo de resultado, chave de JSON ou parâmetro novo, compatível com o uso anterior | minor (`0.2.0`) |
| Parâmetro renomeado ou removido, ou mudança incompatível no JSON (`schema_version`) | major (a partir de `1.0.0`) |

Para lançar uma versão, altere a versão em `network_mapper/__init__.py` e em `atrox-tool.toml`, mova as entradas de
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
atrox run <id> --param local=true --param plan=true
atrox run <id> --param local=true
atrox run <id> --param target=192.168.1.0/24 --param names=true
```

O `<id>` é o número do catálogo exibido por `atrox tools list`. O manifesto declara 7 parâmetros tipados (`target`,
`local`, `plan`, `rate`, `timeout_ms`, `names`, `output_format`), e a interface gráfica monta o formulário a partir
deles. Informe `target` ou marque `local`, nunca os dois.

Ao final da execução, o ATROX mostra os campos do resultado estruturado:

| Campo | Quando aparece |
| --- | --- |
| `Alvo`, `Redes`, `Situação`, `Hosts ativos`, `Conexões testadas`, `Quantidade de ativos` | Sempre |
| `Gateway padrão` | Quando há rota padrão |
| `Este computador` | Quando um endereço deste computador está no alvo |
| `Ativos` | Quando há host ativo: endereço com marcadores, fabricante ou tipo e nome |
| `Fabricantes ou tipos` | Quando algum host tem MAC |
| `Nomes` | Com `names`, quando algum nome foi encontrado |
| `Observações` | Quando houver |

Cada campo tem no máximo 2000 caracteres; a lista completa está na saída da execução. O arquivo de resultado só é
escrito quando o ATROX define `ATROX_RESULT_FILE`. Ele é aberto com `O_NOFOLLOW` e permissão `0600`. Uma falha ao
escrevê-lo vira aviso no stderr e não altera o código de saída.

### API Python

```python
from network_mapper.api import MapOptions, create_map_service

service = create_map_service()
target = service.local_target()
plan = service.plan(target, MapOptions(names=True))
result = service.map(target, MapOptions(names=True))

[(str(host.address), host.hardware.label if host.hardware else None) for host in result.hosts]
```

- `map` devolve `MapResult` (dataclasses imutáveis), nunca texto. Alvo inválido ou fora do escopo levanta
  `InvalidTargetError` ou `OutOfScopeError`; `--local` impossível levanta `LocalNetworkError`.
- `plan` e `local_target` não enviam pacotes e servem para a tela de confirmação.
- A varredura, o ambiente do host (rotas, ARP), o PTR e o relógio são portas (`typing.Protocol`), então a GUI e os
  testes podem injetar outras.

## Limitações conhecidas

- Só TCP e ARP. Um host que descarta todo TCP e está atrás de um roteador não aparece.
- Em IPv6, o cache de vizinhos não está em `/proc` (só por netlink), então só a resposta TCP conta.
- O cache ARP guarda entradas por alguns minutos: um host desligado há pouco ainda pode aparecer como ativo pelo ARP.
- O fabricante vem só da tabela curada; a maioria dos MACs aparece como "fabricante fora da tabela". Celulares
  modernos usam MAC aleatório.
- "Este computador" não mostra o MAC da própria máquina, porque o ARP não guarda o próprio endereço.
- Um firewall entre você e a rede pode recusar conexões no lugar dos hosts. Quando quase todos respondem, a
  ferramenta avisa.
- `--local` mapeia só a interface da rota padrão. As demais redes conectadas são citadas nas observações.
- Até 1022 hosts e 270 segundos por execução (260 com `--names`). Redes maiores precisam ser divididas.

## Considerações de segurança

- **Tráfego ativo.** Use somente em redes próprias ou com autorização por escrito. Mapear rede de terceiros sem
  autorização pode violar a lei e o contrato do provedor.
- O escopo é uma lista do que é permitido, não do que é proibido. Não existe opção para endereço público.
- `--plan` e `--local` não enviam pacotes: leem arquivos de `/proc` e usam `connect` em socket UDP, que só consulta
  a tabela de rotas do kernel.
- `--names` envia consultas PTR ao servidor DNS configurado no sistema (e pode consultar `/etc/hosts` ou mDNS,
  conforme o `nsswitch`). O servidor DNS fica sabendo quais endereços internos estão ativos.
- Sem varredura SYN ou furtiva, sem pacotes forjados, sem socket raw, sem root, sem tentativa de senha e sem envio
  de dados.
- Limites: 500 conexões por segundo, 128 simultâneas, 2 segundos por conexão, 1022 hosts, 7154 conexões e 270
  segundos por execução, abaixo dos 300 segundos do perfil `host-safe`. Planos que não cabem são recusados antes de
  começar.
- As portas são testadas alternando os hosts, para não concentrar as conexões em uma máquina só.
- Textos vindos de fora (nome reverso, arquivos de `/proc`) são tratados como não confiáveis: tamanho limitado e
  caracteres de controle escapados.
- O resultado descreve os equipamentos da sua rede. Trate arquivos exportados como informação interna.
- Sem `shell`, sem `subprocess`, sem `eval`. Argumentos validados (`argparse`, `ipaddress`, faixas).

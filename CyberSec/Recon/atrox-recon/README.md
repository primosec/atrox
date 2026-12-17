# ATROX Recon

Ferramenta 01 do ATROX CyberSec Workbench. Faz reconhecimento técnico **autorizado** de domínios e endereços IP:
DNS, registro RDAP, rede e ASN, subdomínios, certificado TLS e cabeçalhos HTTP. Gera relatórios em JSON, TXT
e HTML.

| Campo | Valor |
| --- | --- |
| Identificador | `recon.atrox_recon` |
| Versão | 0.1.0 (alfa) |
| Categoria | `recon` (risco base médio) |
| Linguagem | Python 3.11 ou superior, somente biblioteca padrão |
| Ponto de entrada | `main.py` |
| Perfil sugerido | `host-safe` (sugestão; a aprovação é sempre humana) |

## Objetivos

- Reunir, numa única análise, as informações públicas que normalmente exigem `dig`, `whois`, `openssl s_client`
  e `curl -I`.
- Deixar claro, antes de qualquer consulta, **o que será consultado, para qual destino e com qual tipo de
  tráfego**.
- Oferecer uma API Python independente da interface, consumida hoje pela CLI e amanhã pela interface PySide6.
- Nunca falhar por inteiro: cada módulo informa o próprio status e devolve resultados parciais.

## Funcionalidades e tráfego de rede

| Módulo | O que faz | Para onde vai o tráfego | Classe | Padrão |
| --- | --- | --- | --- | --- |
| Inteligência de domínio | Valida e normaliza o alvo (IDNA, URL, IPv4, IPv6), estima o domínio principal, organiza registros por categoria | nenhum | local | sempre |
| Mapeamento DNS | A, AAAA, CNAME, MX, NS, TXT, SOA, `_dmarc` TXT e endereços dos servidores MX e NS; aponta inconsistências | resolvedor DNS configurado | passiva | ligado |
| Registro WHOIS/RDAP | Registrador, datas de registro e expiração, estados, DNSSEC, titular quando público | bootstrap da IANA e servidor RDAP do TLD | passiva, terceiros | ligado |
| Inteligência de IP e ASN | Escopo do endereço, rede, faixa, organização, país, ASN e nome do AS | RDAP do RIR e `asn.cymru.com` via DNS | passiva, terceiros | ligado |
| Coleta de subdomínios | Valida nomes informados, consulta Certificate Transparency, deduplica, resolve e registra a origem de cada nome | resolvedor DNS e `crt.sh` | passiva | só com `--subdomain`, `--subdomains` ou `--passive-sources` |
| Inspeção SSL/TLS | Versão negociada, cifra, subject, emissor, SANs, validade, assinatura, impressão digital, alertas | o próprio alvo, porta 443 | **ativa** | só com `--tls` |
| Cabeçalhos HTTP | Servidor declarado, tecnologias expostas, cabeçalhos de segurança, cookies, CORS, redirecionamento para HTTPS | o próprio alvo, HTTPS e HTTP | **ativa** | só com `--http` |

Inconsistências e alertas detectados (cada um com severidade informativo, baixo, médio ou alto):

- DNS: domínio inexistente, CNAME junto com outros registros, TTL 0, servidor de nomes único, servidores MX ou NS
  sem endereço ou apontando para CNAME, SPF ausente, duplicado, `+all` ou `?all`, DMARC ausente ou `p=none`.
- RDAP: registro expirado ou expirando, registro recente, estados `hold` e exclusão pendente, DNSSEC desabilitado.
- TLS: falha de validação, protocolo obsoleto, certificado expirado, ainda não válido ou expirando, autoassinado,
  assinatura SHA-1 ou MD5, nome não coberto (quando lido sem validação).
- HTTP: ausência de HSTS, CSP, X-Content-Type-Options, proteção contra clickjacking, Referrer-Policy e
  Permissions-Policy; HSTS curto; CSP com `unsafe-inline`; versão exposta em `Server`; `X-Powered-By`; cookies sem
  `Secure`, `HttpOnly` ou `SameSite`; CORS com `*` e credenciais; HTTP sem redirecionamento para HTTPS.

O que a ferramenta **não** faz: varredura de portas, força bruta, enumeração por lista de palavras, crawling,
exploração, autenticação, transferência de zona e execução de comandos externos.

## Estrutura interna

```text
atrox-recon/
├── atrox-tool.toml           manifesto lido pelo ATROX
├── main.py                   ponto de entrada (só chama a CLI)
├── pyproject.toml            configuração de ruff, mypy e pytest (desenvolvimento)
├── requirements.txt          vazio: nenhuma dependência de execução
├── atrox_recon/
│   ├── __init__.py           identificador, nome, versão e User-Agent
│   ├── api.py                API pública para integração
│   ├── composition.py        monta o serviço com os adaptadores reais
│   ├── domain/               alvo, registros DNS, achados, resultados (dataclasses imutáveis), erros
│   ├── config/               ReconConfig: timeouts, limites e orçamento, com validação de faixa
│   ├── application/          ReconService, plano de consultas, contexto de execução, cancelamento, portas
│   ├── modules/              um módulo por funcionalidade: dns_mapper, domain_intel, rdap_intel, ip_intel,
│   │                         subdomains, tls_inspector, http_headers, header_analysis
│   ├── infrastructure/       cliente DNS UDP/TCP próprio, cliente HTTPS JSON com limites, sonda de cabeçalhos,
│   │                         sonda TLS, parser X.509 DER, diretório RDAP da IANA, crt.sh, relógio
│   ├── reports/              JSON, TXT e HTML a partir das mesmas seções; gravação privada em disco
│   └── cli/                  argparse em português, plano, sinais e códigos de saída
└── tests/                    pytest, sem rede (sockets bloqueados por fixture)
```

Regras de dependência: `domain` não importa nada do projeto; `application` e `modules` dependem de `domain`,
`config` e das portas; `infrastructure` implementa as portas; `cli` e `api` usam `composition`.

## Dependências

Nenhuma dependência de execução: DNS, RDAP, TLS, HTTP e X.509 usam somente a biblioteca padrão (`socket`, `ssl`,
`http.client`, `json`, `ipaddress`). Isso segue o padrão do ATROX, que executa ferramentas com o `python3` do
sistema e não instala pacotes. Por isso o `requirements.txt` está vazio.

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

| Opção | Efeito |
| --- | --- |
| `--plan` | Lista as consultas, destinos e classes de tráfego e sai **sem acessar a rede** |
| `--subdomain NOME`, `--subdomains A,B` | Subdomínios conhecidos a verificar |
| `--passive-sources` | Consulta o `crt.sh` (serviço de terceiros) |
| `--tls` | **Ativo**: handshake TLS com validação na porta 443 |
| `--tls-inspect-invalid` | **Ativo**: se a validação falhar, segundo handshake sem validação só para ler o certificado |
| `--http` | **Ativo**: cabeçalhos de `https://alvo/` e `http://alvo/` |
| `--skip dns\|rdap\|ip` | Desativa um módulo passivo |
| `--resolver IP` | Resolvedor DNS (padrão: primeiro `nameserver` de `/etc/resolv.conf`) |
| `--timeout N` | Tempo máximo por consulta, 1 a 60 s (padrão 8) |
| `--budget N` | Tempo máximo total, 10 a 3600 s (padrão 240) |
| `--format text\|json` | Saída padrão legível ou JSON puro |
| `--output-dir DIR` | Diretório dos relatórios |
| `--report-format json\|txt\|html` | Formatos a gravar (padrão: os três) |
| `--no-report` | Não grava arquivos |
| `-v`, `-vv` | Diagnóstico no stderr |

Códigos de saída: `0` completo, `1` parcial ou com falha em algum módulo, `2` entrada inválida, `3` cancelado
(Ctrl+C, SIGTERM ou orçamento esgotado).

Sem argumentos, a ferramenta mostra a ajuda e não faz nenhuma consulta.

## Exemplos de uso

```bash
python3 main.py example.com --plan
python3 main.py example.com
python3 main.py example.com --tls --http
python3 main.py example.com --subdomains=www.example.com,api.example.com --passive-sources
python3 main.py https://www.example.com/login --tls
python3 main.py 192.0.2.10 --format=json --no-report
python3 main.py example.com --resolver 1.1.1.1 --timeout 5 --budget 60 --output-dir /tmp/recon
```

## Exemplo de saída

Trecho real do relatório TXT de `python3 main.py example.com --tls --http` (execução de 17/12/2026, código de
saída 0):

```text
Resumo técnico
--------------
  Alvo example.com (domínio) analisado em 0.8 s; situação geral: concluído
  Domínio principal estimado: example.com
  DNS: 2 IPv4, 2 IPv6, 1 MX, 2 NS
  Registro: registrador RESERVED-Internet Assigned Numbers Authority; expiração 2027-08-13
  IP 104.20.23.154: AS13335 CLOUDFLARENET - Cloudflare, Inc., US; Cloudflare, Inc.
  IP 172.66.147.243: AS13335 CLOUDFLARENET - Cloudflare, Inc., US; Cloudflare, Inc.
  IP 2606:4700:10::6814:179a: AS13335 CLOUDFLARENET - Cloudflare, Inc., US; Cloudflare, Inc.
  IP 2606:4700:10::ac42:93f3: AS13335 CLOUDFLARENET - Cloudflare, Inc., US; Cloudflare, Inc.
  TLS TLSv1.3: certificado validado, expira em 67 dia(s)
  HTTP: servidor cloudflare; 6 cabeçalho(s) de segurança ausente(s)
  Alertas: 3 médio, 3 baixo, 1 informativo

Alertas
-------
  [MÉDIO] http.missing.content-security-policy  Content-Security-Policy ausente
  [MÉDIO] http.missing.strict-transport-security  HSTS ausente: o navegador aceita rebaixamento para HTTP
  [MÉDIO] http.no_redirect                    HTTP não redireciona para HTTPS
  [BAIXO] http.missing.referrer-policy        Referrer-Policy ausente
  [BAIXO] http.missing.x-content-type-options  X-Content-Type-Options ausente
  [BAIXO] http.missing.x-frame-options        Proteção contra clickjacking ausente (X-Frame-Options ou frame-ancestors)
  [INFORMATIVO] http.missing.permissions-policy     Permissions-Policy ausente
```

O relatório JSON (`schema_version` 1) tem as chaves `tool`, `target`, `status`, `started_at`, `finished_at`,
`duration_seconds`, `resolver`, `executed_modules`, `summary`, `findings`, `errors`, `sources`, `plan`, `modules`
e `data` (`domain`, `dns`, `rdap`, `ip`, `subdomains`, `tls`, `http`).

## Relatórios

Por padrão os três formatos são gravados em `$XDG_DATA_HOME/atrox-recon/reports` ou, sem essa variável (caso do
ambiente mínimo do ATROX), em `~/.local/share/atrox-recon/reports`. No Windows, `%LOCALAPPDATA%\atrox-recon\reports`.

- Diretório criado com permissão 0700 e arquivos com 0600, sem sobrescrever (`O_EXCL`) e sem seguir links.
- Nome: `recon-<alvo>-<AAAAMMDDTHHMMSSZ>-<sufixo aleatório>.<formato>`.
- O HTML é autocontido, sem JavaScript, com Content-Security-Policy `default-src 'none'; style-src
  'unsafe-inline'`, e escapa todo dado externo.
- Os relatórios ficam fora da pasta da ferramenta e fora do repositório do workbench. Eles não vão para o banco
  do ATROX.

## Testes

```bash
cd CyberSec/Recon/atrox-recon
../../../.venv/bin/pytest
../../../.venv/bin/ruff check .
../../../.venv/bin/ruff format --check .
../../../.venv/bin/mypy
```

São 196 testes, todos sem rede: uma fixture automática bloqueia `connect`, `sendto`, `create_connection` e
`getaddrinfo`. DNS, HTTP e TLS são testados com sockets e conexões simulados, respostas DNS montadas byte a byte,
documentos RDAP de exemplo e um certificado X.509 de teste em `tests/fixtures`. `test_manifest.py` valida o
manifesto com o leitor real do ATROX quando o pacote `atrox` está disponível e confere se a versão do código, a
do manifesto e a do CHANGELOG são iguais. O CI do repositório roda essas mesmas verificações a cada push.

## Versionamento

A ferramenta segue o Versionamento Semântico, independente da versão do ATROX. As mudanças ficam no
[CHANGELOG.md](CHANGELOG.md) e as tags têm o formato `atrox-recon/vX.Y.Z`.

| Mudança | Versão |
| --- | --- |
| Correção sem mudar parâmetros nem o formato do JSON | patch (`0.1.1`) |
| Módulo, alerta ou parâmetro novo, compatível com o uso anterior | minor (`0.2.0`) |
| Parâmetro renomeado ou removido, ou mudança incompatível no JSON (`schema_version`) | major (a partir de `1.0.0`) |

Para lançar uma versão, altere a versão em `atrox_recon/__init__.py` e em `atrox-tool.toml`, mova as entradas de
"Não lançado" para a nova seção do CHANGELOG e crie a tag. O processo completo está em
[docs/releases.md](../../../docs/releases.md). Mudar a versão não altera o hash do `main.py`, então não exige nova
aprovação no ATROX. Mudar o `main.py` exige.

## Integração com o ATROX

### Catálogo e execução (funciona hoje)

```bash
atrox dirs add /home/primo/Documentos/sec/workbench/CyberSec
atrox scan
atrox tools show <id>
atrox tools approve <id>
atrox run <id> --param target=example.com --param plan=true
atrox run <id> --param target=example.com --param tls=true --param http=true
```

O `<id>` é o número do catálogo exibido por `atrox tools list`. O manifesto declara 14 parâmetros tipados
(`target`, `plan`, `subdomains`, `passive_sources`, `tls`, `tls_inspect_invalid`, `http`, `skip`, `resolver`,
`timeout`, `budget`, `output_format`, `output_dir`, `no_report`). A interface gráfica monta o formulário a partir
deles. O `budget` do formulário vai até 280 s, abaixo do timeout de 300 s do perfil `host-safe`. O ATROX registra
cada execução no próprio histórico (código de saída, duração, log de saída).

### API Python

```python
from atrox_recon.api import CancellationToken, ReconOptions, create_recon_service, render_html
from atrox_recon.domain.dns import RecordType

service = create_recon_service()
plan = service.plan("example.com", ReconOptions(tls=True))
token = CancellationToken(budget_seconds=120)
result = service.analyze_domain("example.com", ReconOptions(tls=True), token)

result.status
result.dns.values("example.com", RecordType.MX) if result.dns else ()
result.findings
html = render_html(result)
```

- `analyze`, `analyze_domain` e `analyze_ip` devolvem `ReconResult` (dataclasses imutáveis), nunca texto.
- `plan` não acessa a rede e serve para a tela de confirmação.
- `CancellationToken.cancel()` pode ser chamado de outra thread e interrompe a análise entre consultas.
- Os adaptadores de rede são portas (`typing.Protocol`), então a GUI e os testes podem injetar outros.

### Interface PySide6 (próximo passo, não implementado aqui)

1. Executar `service.analyze(...)` num `QRunnable` pelo `TaskRunner` existente, nunca na thread da interface.
2. Mostrar `service.plan(...)` no diálogo de revisão, destacando as linhas `TrafficClass.ACTIVE`.
3. Ligar o botão de cancelar a `CancellationToken.cancel()`.
4. Renderizar `ReconResult` com `reports.sections.build_sections`, que já agrupa os dados em seções e linhas.

### Persistência (pontos de integração documentados)

A ferramenta não acessa o banco do ATROX e não cria banco próprio. Hoje o ATROX já guarda a execução (ferramenta,
perfil, argumentos, código de saída, duração e log). Para um histórico específico de reconhecimento, o núcleo
precisaria de um canal de resultado estruturado (item `[output]` do plano do ATROX). Os metadados a persistir
seriam `tool_id`, `tool_version`, alvo normalizado, data e hora, módulos executados, status, contagem de alertas
por severidade e o caminho do relatório. O conteúdo completo continua nos arquivos.

## Limitações conhecidas

- O domínio principal é estimado sem a Public Suffix List, com uma tabela de sufixos de vários níveis
  (`com.br`, `co.uk` e outros). Sufixos fora da tabela podem ser estimados errado.
- WHOIS pela porta 43 não está implementado: TLDs sem RDAP aparecem como "não executado" no módulo de registro.
- DNSSEC não é validado localmente: o resolvedor configurado é confiável por definição.
- O handshake TLS usa as versões que o OpenSSL local aceita. Servidores só com TLS 1.0 ou 1.1 aparecem como
  "versões de TLS recusadas", sem detalhar o certificado.
- O ASN depende do serviço público da Team Cymru via DNS. O `crt.sh` costuma ser lento e pode falhar ou atingir o
  limite de tamanho (10 MB) em domínios grandes. Nesses casos o módulo fica parcial ou com falha, sem afetar os
  outros.
- No Windows não há `/etc/resolv.conf`: informe `--resolver`.

## Considerações de segurança

- Use somente em alvos próprios ou com autorização por escrito. Consultas ativas (`--tls`, `--http`) tocam o alvo
  diretamente e aparecem nos logs dele.
- Nenhuma operação de rede acontece ao abrir a ferramenta ou sem alvo. `--plan` mostra tudo antes.
- A validação de certificados nunca é desativada em silêncio. Ler um certificado inválido exige
  `--tls-inspect-invalid`, e o relatório marca essa leitura.
- Sem `shell`, sem `subprocess`, sem `eval`. Argumentos validados (`argparse`, IDNA, `ipaddress`, faixas).
- Limites: tempo por consulta, orçamento total, 400 consultas por análise, 2 MB por resposta RDAP, 10 MB para o
  `crt.sh`, 64 KB de corpo HTTP, 3 redirecionamentos dentro do mesmo domínio, até 4 IPs e 100 subdomínios
  resolvidos.
- IDs de transação DNS aleatórios (`secrets`), respostas com ID ou pergunta divergente descartadas, ponteiros de
  compressão com limite contra laços.
- Todo texto externo (TXT, cabeçalhos, RDAP, certificados) tem caracteres de controle escapados antes de ir para
  o terminal ou para os relatórios.
- Nenhuma credencial ou token é usado ou armazenado.

# Guia de uso do ATROX Recon

Este guia explica para que serve o ATROX Recon, o que ele faz, como usar e como ler o resultado. Detalhes de
arquitetura, testes e integração estão no [README.md](README.md).

## 1. Para que serve

O ATROX Recon responde, numa única execução, às perguntas que aparecem no início de qualquer trabalho autorizado
sobre um domínio ou um IP:

- Para onde esse domínio aponta? Quem responde pelo DNS e pelo e-mail dele?
- Quem é o registrador, quando o domínio foi registrado e quando expira?
- A quem pertencem os IPs? Em qual rede e em qual ASN eles estão?
- Quais subdomínios conhecidos existem e quais deles ainda resolvem?
- O certificado TLS é válido, cobre o nome certo e está perto de expirar?
- O site aplica os cabeçalhos de segurança básicos e redireciona HTTP para HTTPS?

Sem a ferramenta, isso exige `dig`, `whois`, `openssl s_client`, `curl -I`, consultas ao crt.sh e anotações à mão.
O ATROX Recon junta tudo num relatório padronizado, com alertas classificados por severidade.

**Casos de uso típicos**

| Situação | O que a ferramenta entrega |
| --- | --- |
| Início de um pentest ou red team autorizado | Mapa inicial do alvo, sem tocar nele (modo padrão é passivo) |
| Revisão de postura do próprio domínio | SPF, DMARC, DNSSEC, certificado e cabeçalhos HTTP com alertas |
| Auditoria de inventário | Subdomínios que ainda resolvem e para quais IPs e redes apontam |
| Resposta a incidente | Dono do IP, ASN, idade do domínio (domínios recém-registrados geram alerta) |
| Acompanhamento de vencimentos | Alerta de domínio e certificado expirando em até 30 dias |

**O que a ferramenta não faz:** varredura de portas, força bruta, descoberta de subdomínios por lista de palavras,
crawling, exploração de vulnerabilidades, login em sistemas ou execução de comandos. Para essas tarefas, use outras
ferramentas do ATROX com o perfil adequado.

## 2. Antes de começar

**Autorização.** Use somente em alvos próprios ou com autorização por escrito. As consultas padrão são passivas,
mas `--tls` e `--http` conectam diretamente no alvo e aparecem nos logs dele.

**Tipos de tráfego.** Cada consulta pertence a uma destas classes, e o plano mostra a classe de cada uma:

| Classe | Significado | Quando acontece |
| --- | --- | --- |
| local, sem rede | Processamento na sua máquina | Sempre |
| passiva, via resolvedor DNS | Consultas DNS ao seu resolvedor, não ao alvo | Por padrão |
| passiva, em serviços públicos de terceiros | IANA, servidores RDAP, Team Cymru, crt.sh | Por padrão (crt.sh só com opção) |
| ativa, contato direto com o alvo | Conexão TLS e requisições HTTP ao servidor do alvo | Só com `--tls` ou `--http` |

**Requisitos.** Python 3.11 ou superior e acesso a um resolvedor DNS. Não há pacotes para instalar.

## 3. Primeiro passo recomendado: ver o plano

Antes de qualquer análise, peça o plano. Ele lista cada consulta, a classe de tráfego e o destino, **sem acessar a
rede**:

```bash
python3 main.py exemplo.com.br --plan --tls --http --subdomains=www.exemplo.com.br
```

Saída real:

```text
ATROX Recon 1.0.0
Alvo: exemplo.com.br (domínio)
Consultas planejadas:
  [local, sem rede] Inteligência de domínio: Validação e normalização do alvo exemplo.com.br (domínio) | destino: nenhum
  [passiva, via resolvedor DNS] Mapeamento DNS: Registros A, AAAA, CNAME, MX, NS, TXT e SOA de exemplo.com.br, TXT de _dmarc.exemplo.com.br e endereços de até 10 servidor(es) MX e NS | destino: 127.0.0.53
  [passiva, em serviços públicos de terceiros] Registro WHOIS/RDAP: Dados públicos de registro de exemplo.com.br | destino: https://data.iana.org/rdap/ e servidor RDAP do TLD .br
  [passiva, via resolvedor DNS] Coleta de subdomínios: Resolução A e AAAA de 1 subdomínio(s) informado(s) | destino: 127.0.0.53
  [passiva, em serviços públicos de terceiros] Inteligência de IP e ASN: Rede, organização e ASN de até 4 endereço(s) obtidos no DNS | destino: https://data.iana.org/rdap/, servidor RDAP do RIR e asn.cymru.com via 127.0.0.53
  [ativa, contato direto com o alvo] Inspeção SSL/TLS: Handshake TLS com validação do certificado | destino: exemplo.com.br:443
  [ativa, contato direto com o alvo] Análise de cabeçalhos HTTP: Requisição HEAD (GET limitado se HEAD não for aceito), até 3 redirecionamento(s) dentro de exemplo.com.br | destino: https://exemplo.com.br/ e http://exemplo.com.br/
Consultas ATIVAS ao alvo solicitadas: Inspeção SSL/TLS, Análise de cabeçalhos HTTP. Use somente com autorização.
```

Sem `--plan`, a saída em texto mostra esse mesmo plano no início, antes de executar.

## 4. Como usar pelo ATROX

### 4.1 Pela linha de comando do ATROX

Feito uma única vez:

```bash
atrox dirs add /home/primo/Documentos/sec/workbench/CyberSec
atrox scan
atrox tools list
atrox tools show <id>
atrox tools approve <id>
```

`<id>` é o número que o `atrox tools list` mostra para o ATROX Recon. A aprovação associa o perfil `host-safe`
e fixa o hash do `main.py`. Se o arquivo mudar, o ATROX exige nova revisão.

Execuções:

```bash
atrox run <id> --param target=example.com --param plan=true
atrox run <id> --param target=example.com
atrox run <id> --param target=example.com --param tls=true --param http=true
atrox run <id> --param target=example.com --param passive_sources=true --param budget=200
atrox run <id> --param target=192.0.2.10 --param output_format=json --param no_report=true
```

O ATROX mostra os argumentos montados e pede confirmação antes de executar.

### 4.2 Pela interface gráfica do ATROX

1. Em Ferramentas, selecione **ATROX Recon** (categoria Recon).
2. Na primeira vez, use **Revisar e aprovar** e confirme o perfil `host-safe`.
3. Ao executar, a revisão de execução mostra um formulário montado a partir do manifesto:

| Campo no formulário | Parâmetro | Observação |
| --- | --- | --- |
| Alvo (domínio, IP ou URL http/https) | `target` | Obrigatório |
| Somente listar as consultas (sem rede) | `plan` | Recomendado na primeira execução |
| Subdomínios conhecidos (separados por vírgula) | `subdomains` | Até 50 nomes |
| Buscar subdomínios no crt.sh (terceiro) | `passive_sources` | Pode demorar em domínios grandes |
| ATIVO: inspecionar TLS do alvo (porta 443) | `tls` | Contato direto com o alvo |
| ATIVO: ler certificado inválido sem validação | `tls_inspect_invalid` | Exige o campo TLS marcado |
| ATIVO: ler cabeçalhos HTTP e HTTPS do alvo | `http` | Contato direto com o alvo |
| Desativar um módulo passivo | `skip` | `dns`, `rdap` ou `ip` |
| Resolvedor DNS (IP) | `resolver` | Padrão: o resolvedor do sistema |
| Tempo máximo por consulta (segundos) | `timeout` | 1 a 60, padrão 8 |
| Tempo máximo total (segundos) | `budget` | 10 a 280, padrão 240 |
| Formato da saída | `output_format` | `text` (padrão) ou `json` |
| Diretório dos relatórios | `output_dir` | Caminho absoluto e existente |
| Não gravar arquivos de relatório | `no_report` | Só a saída na tela |

4. Revise os argumentos exibidos e confirme. A saída aparece no histórico de execuções do ATROX.

Uma página dedicada da ferramenta na interface, com tabelas e alertas em vez de texto, ainda não existe. Ela está
entre as próximas etapas.

## 5. Como usar direto, sem o ATROX

Dentro da pasta da ferramenta:

```bash
python3 main.py ALVO [opções]
python3 main.py --help
```

### Receitas

| Objetivo | Comando |
| --- | --- |
| Ver o que seria consultado | `python3 main.py example.com --plan` |
| Mapa passivo padrão (DNS, RDAP, IP e ASN) | `python3 main.py example.com` |
| Revisão completa do próprio site | `python3 main.py example.com --tls --http` |
| Conferir subdomínios conhecidos | `python3 main.py example.com --subdomains=www.example.com,api.example.com` |
| Descobrir subdomínios por Certificate Transparency | `python3 main.py example.com --passive-sources --budget 600` |
| Analisar a partir de uma URL | `python3 main.py https://www.example.com/login --tls` |
| Investigar um IP | `python3 main.py 192.0.2.10` |
| Certificado que falha na validação | `python3 main.py example.com --tls --tls-inspect-invalid` |
| Usar outro resolvedor | `python3 main.py example.com --resolver 1.1.1.1` |
| Integrar com outro script | `python3 main.py example.com --format json --no-report` |
| Só e-mail e DNS, sem RDAP e IP | `python3 main.py example.com --skip rdap --skip ip` |
| Relatório só em HTML num diretório escolhido | `python3 main.py example.com --report-format html --output-dir /tmp/recon` |

Alvos aceitos: domínio (inclusive com acentos, como `açaí.com.br`), IPv4, IPv6 e URL `http://` ou `https://` nas
portas 80 ou 443. URLs com usuário e senha são recusadas.

## 6. Como ler o resultado

### 6.1 Situação geral e situação de cada módulo

| Situação | Significado |
| --- | --- |
| concluído | Todos os módulos executados terminaram sem erro |
| parcial | Parte dos módulos ou das consultas falhou; o que foi coletado está no relatório |
| falhou | Todos os módulos executados falharam (geralmente rede ou resolvedor indisponível) |
| não executado | O módulo não foi pedido ou não se aplica (por exemplo, TLD sem servidor RDAP) |
| cancelado | Ctrl+C, SIGTERM ou tempo total esgotado |

Um módulo que falha não interrompe os outros. A seção **Erros** do relatório diz o que falhou e por quê.

### 6.2 Seções do relatório

Identificação, Resumo técnico, Módulos, Alertas, Domínio, Registros DNS, RDAP, IP e ASN, TLS, HTTP, Subdomínios,
Erros, Fontes (de onde veio cada dado) e Consultas planejadas.

### 6.3 Alertas

Severidades: **alto**, **médio**, **baixo** e **informativo**. Os alertas indicam pontos a revisar e não confirmam
nenhuma vulnerabilidade explorável.

**DNS e e-mail**

| Código | Severidade | O que significa |
| --- | --- | --- |
| `dns.nxdomain` | médio | O domínio não existe no DNS |
| `dns.cname_conflict` | médio | CNAME junto com outros registros no mesmo nome (viola a RFC 1034) |
| `dns.host_without_address` | médio | Servidor MX ou NS sem endereço IP |
| `dns.host_cname` | baixo | Servidor MX ou NS apontando para CNAME |
| `dns.single_ns` | baixo | Apenas um servidor de nomes |
| `dns.zero_ttl` | baixo | Registro com TTL 0 |
| `dns.spf_missing` | médio se há MX, senão baixo | Nenhum SPF publicado |
| `dns.spf_multiple` | médio | Mais de um SPF (a RFC 7208 exige um) |
| `dns.spf_pass_all` | alto | SPF com `+all`: qualquer servidor pode enviar e-mail em nome do domínio |
| `dns.spf_neutral` | baixo | SPF termina em `?all` |
| `dns.dmarc_missing` | médio se há MX, senão baixo | Nenhum DMARC publicado |
| `dns.dmarc_none` | baixo | DMARC com `p=none` (só monitora) |

**Registro (RDAP)**

| Código | Severidade | O que significa |
| --- | --- | --- |
| `rdap.expired` | alto | Registro expirado |
| `rdap.deletion` | alto | Domínio em processo de exclusão |
| `rdap.expiring` | médio | Expira em até 30 dias |
| `rdap.hold` | médio | Domínio em estado hold, fora do DNS |
| `rdap.no_dnssec` | baixo | DNSSEC não habilitado |
| `rdap.recent` | informativo | Registrado há menos de 30 dias (comum em phishing) |
| `rdap.not_found` | informativo | Não consta no RDAP; pode não estar registrado |

**TLS**

| Código | Severidade | O que significa |
| --- | --- | --- |
| `tls.unverified` | alto | O certificado não passou na validação |
| `tls.expired` / `tls.not_yet_valid` | alto | Fora do período de validade |
| `tls.name_mismatch` | alto | O certificado não cobre o nome do alvo |
| `tls.weak_protocol` / `tls.protocol` | alto | TLS anterior à versão 1.2 |
| `tls.expiring` | médio | Expira em até 30 dias |
| `tls.self_signed` | médio | Certificado autoassinado |
| `tls.weak_signature` | médio | Assinatura com SHA-1 ou MD5 |

**HTTP**

| Código | Severidade | O que significa |
| --- | --- | --- |
| `http.cors_wildcard` | alto | CORS com origem `*` e credenciais habilitadas |
| `http.cors_null` | médio | CORS aceita a origem `null` |
| `http.no_https` | médio | O site só responde em HTTP |
| `http.no_redirect` | médio | HTTP não redireciona para HTTPS |
| `http.missing.<cabeçalho>` | informativo a médio | Cabeçalho de segurança ausente (HSTS, CSP, X-Content-Type-Options, X-Frame-Options, Referrer-Policy, Permissions-Policy) |
| `http.hsts_short` | baixo | HSTS com duração curta |
| `http.csp_unsafe` | baixo | CSP com `unsafe-inline` ou `unsafe-eval` |
| `http.nosniff` | baixo | X-Content-Type-Options diferente de `nosniff` |
| `http.server_version` | baixo | O cabeçalho Server expõe versão |
| `http.cookie_flags` | médio sem `Secure`, senão baixo | Cookie sem `Secure`, `HttpOnly` ou `SameSite` |

## 7. Onde ficam os relatórios

A cada execução são gravados três arquivos (JSON, TXT e HTML), a menos que você use `--no-report`:

- Linux: `~/.local/share/atrox-recon/reports/` (ou `$XDG_DATA_HOME/atrox-recon/reports/`)
- Windows: `%LOCALAPPDATA%\atrox-recon\reports\`
- Ou o diretório passado em `--output-dir`

Nome: `recon-<alvo>-<data e hora UTC>-<sufixo>.<formato>`, por exemplo
`recon-example.com-20261217T215929Z-9def22.html`. Os arquivos só podem ser lidos pelo seu usuário (permissão
0600) e nunca são sobrescritos.

- **HTML**: para abrir no navegador e anexar a um relatório.
- **TXT**: para leitura rápida no terminal.
- **JSON**: para automação; o campo `schema_version` identifica o formato.

## 8. Códigos de saída

| Código | Significado |
| --- | --- |
| 0 | Análise concluída |
| 1 | Análise parcial ou com falha em algum módulo |
| 2 | Entrada inválida (alvo, opção ou faixa de valor) |
| 3 | Cancelada (Ctrl+C, SIGTERM ou tempo total esgotado) |

## 9. Problemas comuns

| Sintoma | Causa provável | O que fazer |
| --- | --- | --- |
| "Nenhum resolvedor DNS encontrado" | Sem `/etc/resolv.conf` (Windows, contêiner) | Informe `--resolver 1.1.1.1` ou o resolvedor da rede |
| Coleta de subdomínios parcial ou com falha | crt.sh lento, fora do ar ou resposta acima de 10 MB | Aumente `--budget` ou tente mais tarde; os outros módulos não são afetados |
| Situação "cancelado" sem você interromper | Tempo total (`--budget`) esgotado | Aumente `--budget`; pelo ATROX o máximo é 280 s |
| RDAP "não executado" | O TLD não publica servidor RDAP | Consulte o WHOIS do TLD manualmente |
| TLS com `tls.unverified` e sem dados do certificado | Validação falhou | Repita com `--tls-inspect-invalid` para ler o certificado |
| TLS "versões de TLS recusadas" | O servidor só aceita versões que o OpenSSL local recusa | É um achado: o servidor não negocia TLS 1.2 ou superior |
| Código 2 ao iniciar | Alvo ou opção inválida | Leia a mensagem; `python3 main.py --help` lista as opções |

## 10. Limites de segurança embutidos

A ferramenta se limita por conta própria para não sobrecarregar o alvo nem os serviços consultados:

- no máximo 400 consultas por análise e 6 em paralelo;
- 8 s por consulta (ajustável de 1 a 60) e 240 s no total (ajustável);
- até 4 IPs analisados, 50 subdomínios informados e 100 subdomínios resolvidos;
- respostas limitadas: 2 MB no RDAP, 10 MB no crt.sh e 64 KB de corpo HTTP;
- até 3 redirecionamentos HTTP, sempre dentro do mesmo domínio ou IP;
- validação de certificado sempre ligada; desligar exige `--tls-inspect-invalid` e o relatório registra isso.

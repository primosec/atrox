# Guia de uso do ATROX URL Collector

Este guia explica para que serve o ATROX URL Collector, o que ele faz, como usar e como ler o resultado.
Detalhes de arquitetura, testes e integração estão no [README.md](README.md).

## 1. Para que serve

Em um reconhecimento autorizado, URLs aparecem por todo lado: no histórico de um proxy, em um HTML salvo, na saída de
um crawler, em arquivos públicos da web. O URL Collector junta essas URLs e responde: **o que existe deste domínio,
de que tipo é, quais parâmetros aceita e por onde vale a pena começar?**

| Situação | O que o resultado ajuda a decidir |
| --- | --- |
| Início de um teste autorizado | Quais hosts, áreas e tipos de arquivo existem antes de tocar no alvo |
| Revisão de um site próprio | Se backups, `.git`, `.env` ou painéis ficaram públicos ou já foram arquivados |
| Depois de um crawler | Como limpar e deduplicar milhares de URLs e separar o que importa |
| Preparação de testes de entrada | Quais nomes de parâmetro existem e quantas URLs usam cada um |

## 2. Antes de começar

**Esta ferramenta não contata o alvo.** Ela lê um arquivo que você já tem e, só se você pedir, faz uma consulta à
Wayback Machine, um serviço público de terceiros.

| Etapa | Destino | Quando |
| --- | --- | --- |
| Validar as opções e montar o plano | nenhum, sem rede | Sempre |
| Ler o arquivo de entrada | o seu computador | Com `--input` |
| Consultar o índice de arquivos da web | `web.archive.org` (terceiros) | Só com `--wayback` |
| Gravar a lista limpa | a pasta que você escolher | Só com `--export-dir` |

**Escopo.** Encontrar uma URL não autoriza testá-la. Use os caminhos de interesse só dentro do escopo combinado por
escrito com o dono do sistema.

**Requisitos.** Python 3.11 ou superior. Não precisa de pacotes nem de chave de API.

## 3. Primeiro passo recomendado: ver o plano

O plano confere as opções, o arquivo e a pasta de exportação, **sem acessar a rede e sem ler o conteúdo do
arquivo**:

```bash
python3 main.py --input=/caminho/urls.txt --domain=example.com --wayback --plan
```

Saída real (com `--input` de um arquivo de teste e sem `--wayback`):

```text
ATROX URL Collector 0.1.0
Plano
-----
  Fonte                   arquivo local: /caminho/amostra.txt
  Escopo                  somente example.com
  Tráfego                 nenhum, só leitura do arquivo local
  Limites                 arquivo até 16 MiB, até 50.000 URLs únicas, URL de até 2.048 caracteres
  O alvo nunca é contatado: só o arquivo informado e, com --wayback, o arquivo público da web.
```

Com `--wayback`, aparecem também a URL exata que será consultada, o limite de linhas e o tempo máximo. Confira
principalmente **Escopo** e **Tráfego**. Sem `--plan`, a saída em texto mostra esse mesmo plano no início.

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

`<id>` é o número que o `atrox tools list` mostra para o ATROX URL Collector. A aprovação associa o perfil
`host-safe` e fixa o hash do `main.py`. Se o arquivo mudar, o ATROX exige nova revisão.

Execuções:

```bash
atrox run <id> --param input=/caminho/urls.txt --param domain=example.com --param plan=true
atrox run <id> --param input=/caminho/urls.txt --param domain=example.com
atrox run <id> --param input=/caminho/urls.txt --param domain=example.com --param subdomains=true
atrox run <id> --param domain=example.com --param wayback=true --param wayback_limit=2000
atrox run <id> --param input=/caminho/urls.txt --param domain=example.com --param export_dir=/caminho/saida
atrox run <id> --param input=/caminho/urls.txt --param output_format=json
```

O ATROX mostra os argumentos montados e pede confirmação antes de executar. Ao final, além da saída, ele mostra o
painel **Resultado** com os campos estruturados (seção 6.4).

### 4.2 Pela interface gráfica do ATROX

1. Em Ferramentas, selecione **ATROX URL Collector** (categoria Recon).
2. Na primeira vez, use **Revisar e aprovar** e confirme o perfil `host-safe`.
3. Ao executar, a revisão de execução mostra um formulário montado a partir do manifesto:

| Campo no formulário | Parâmetro | Observação |
| --- | --- | --- |
| Arquivo com URLs ou texto (lista, HTML salvo, saída de ferramentas) | `input` | Caminho absoluto; link simbólico é recusado |
| Domínio do escopo (por exemplo example.com) | `domain` | Obrigatório com a Wayback Machine |
| Incluir os subdomínios no escopo | `subdomains` | `www`, `api`, `cdn` e outros |
| Consultar a Wayback Machine (tráfego passivo para terceiros) | `wayback` | Uma consulta HTTPS a `web.archive.org` |
| Máximo de URLs pedidas à Wayback Machine | `wayback_limit` | 1 a 50000, padrão 5000 |
| Tempo máximo da consulta à Wayback Machine (segundos) | `wayback_timeout` | 5 a 120, padrão 60 |
| Pasta para exportar a lista limpa de URLs | `export_dir` | Pasta existente, fora da pasta da ferramenta |
| Somente mostrar o plano (sem rede) | `plan` | Recomendado na primeira execução |
| Formato da saída | `output_format` | `text` (padrão) ou `json` |

4. Revise os argumentos exibidos e confirme. A saída e os campos do resultado ficam no histórico de execuções.

## 5. Como usar direto, sem o ATROX

```bash
cd /home/primo/Documentos/sec/workbench/CyberSec/Recon/url-collector
python3 main.py --help
python3 main.py --input=ARQUIVO --domain=DOMÍNIO [opções]
```

### Receitas

| Objetivo | Comando |
| --- | --- |
| Ver o que vai acontecer, sem rede | `python3 main.py --input=urls.txt --domain=example.com --plan` |
| Organizar uma lista do próprio domínio | `python3 main.py --input=urls.txt --domain=example.com` |
| Incluir os subdomínios | `python3 main.py --input=urls.txt --domain=example.com --subdomains` |
| Tirar URLs de um HTML salvo | `python3 main.py --input=pagina.html --domain=example.com` |
| Organizar tudo, sem filtro de domínio | `python3 main.py --input=urls.txt` |
| Ver o que já foi arquivado | `python3 main.py --domain=example.com --wayback --wayback-limit=2000` |
| Juntar arquivo e Wayback Machine | `python3 main.py --input=urls.txt --domain=example.com --wayback` |
| Gerar a lista limpa para outra ferramenta | `python3 main.py --input=urls.txt --domain=example.com --export-dir=/tmp/saida` |
| Guardar para comparar depois | `python3 main.py --input=urls.txt --domain=example.com --format=json > urls.json` |

## 6. Como ler o resultado

### 6.1 Seções da saída em texto

| Seção | O que mostra |
| --- | --- |
| Plano | Fontes, escopo, tráfego e limites, antes de começar |
| Resumo | Situação, resultado de cada fonte, URLs únicas, hosts, descartadas e caminhos de interesse |
| Hosts | Quantas URLs de cada host (até 50) |
| Por tipo de arquivo | Cada categoria com a contagem e até 10 exemplos |
| Caminhos de interesse | URLs que costumam merecer atenção, com o motivo (até 100) |
| Parâmetros | Nomes de parâmetro e em quantas URLs aparecem (até 50) |
| Parâmetros que parecem sensíveis | Só os nomes; os valores nunca são mostrados |
| Exportação | Caminho do arquivo criado e quantas URLs ele tem |
| Observações | Fontes limitadas, credenciais removidas, máscaras aplicadas, falha na exportação |

### 6.2 Descartadas

| Motivo | O que aconteceu |
| --- | --- |
| repetida(s) | A mesma URL depois da normalização (`HTTPS://Example.com:443/a#x` é igual a `https://example.com/a`) |
| fora do escopo | Host fora de `--domain` (e dos subdomínios, se pedidos) |
| com esquema recusado | `ftp://`, `file://` e qualquer esquema que não seja http ou https |
| inválida(s) | Host com espaço ou caractere proibido, porta inválida, IPv6 malformado |
| longa(s) demais | Mais de 2048 caracteres depois da normalização |
| além do limite de URLs | Mais de 50 mil URLs únicas na mesma execução |

### 6.3 Máscara de valores

Parâmetros como `token`, `api_key`, `senha`, `session` ou `password` aparecem com o valor `***`, por exemplo
`https://example.com/upload.php?file=a.txt&senha=***`. A mesma máscara vale para o JSON, para o arquivo exportado e
para o resultado do ATROX. Usuário e senha embutidos (`https://usuario:senha@host/`) são removidos e só contados.
Uma URL com valor mascarado ainda serve para mapear a superfície; para testá-la, use o valor do seu ambiente de teste.

### 6.4 Campos do resultado no ATROX

Pelo ATROX, a execução também gera campos estruturados, mostrados no painel **Resultado** e no histórico. Exemplo
real de 21/12/2026 com o arquivo de teste, `domain=example.com`, `subdomains` e `export_dir`:

| Campo | Exemplo real |
| --- | --- |
| Escopo | `example.com e subdomínios` |
| Situação | `concluído` |
| Tráfego | `nenhum, só leitura do arquivo local` |
| Fontes | `arquivo local: 22 candidata(s), 19 nova(s)` |
| URLs únicas | `19` |
| Hosts | `3` |
| Caminhos de interesse | `12` |
| Descartadas | `1 repetida(s), 1 fora do escopo, 1 com esquema recusado (só http e https)` |
| Principais hosts | `example.com (17), www.example.com (1), xn--mnchen-3ya.example.com (1)` |
| Por tipo de arquivo | `Páginas e rotas 9, Código de servidor 3, Scripts 2, Estilos 1, Documentos 1, Compactados 1, Backups e cópias 1, Configuração 1` |
| Interesse por motivo | `painel administrativo 1, login e autenticação 1, API 1, GraphQL 1, documentação de API 1, ...` |
| Exemplos de interesse | `http://example.com/login?next=/painel&session=*** [login e autenticação]; ...` |
| Parâmetros mais comuns | `action (1), api_key (1), file (1), id (1), next (1), senha (1), session (1), token (1), v (1)` |
| Parâmetros sensíveis (valores ocultos) | `api_key (1), senha (1), session (1), token (1)` |
| Lista exportada | `/caminho/saida/urls-example.com-20261221-133728.txt (19 URLs)` |
| Observações | `1 URL(s) traziam usuário ou senha embutidos; as credenciais foram removidas ...` |

## 7. Códigos de saída

| Código | Significado |
| --- | --- |
| `0` | URLs organizadas, mesmo que uma fonte tenha falhado ou sido limitada |
| `1` | Nenhuma URL obtida: arquivo sem URLs do escopo ou Wayback Machine sem resposta |
| `2` | Entrada inválida: nenhuma fonte, domínio inválido, arquivo inexistente ou link simbólico, pasta de exportação inválida |
| `3` | Interrompido com Ctrl+C ou SIGTERM; o resultado parcial é mostrado |

## 8. Problemas comuns

| Sintoma | Causa provável | O que fazer |
| --- | --- | --- |
| "Informe pelo menos uma fonte" | Faltou `--input` e `--wayback` | Informe um arquivo, a Wayback Machine ou os dois |
| "exige o domínio em --domain" | `--wayback` sem `--domain` | Informe o domínio, por exemplo `--domain=example.com` |
| "Informe só o domínio" | Domínio com `https://` ou caminho | Use só `example.com` |
| "link simbólico e não é seguido" | O arquivo de entrada é um link | Informe o caminho do arquivo real |
| "A pasta da ferramenta não recebe arquivos gerados" | `--export-dir` dentro da ferramenta | Escolha outra pasta, por exemplo `/tmp/saida` |
| Wayback Machine "HTTP 503" ou "Temporarily Offline" | O serviço está fora do ar ou sobrecarregado | Tente mais tarde; o resultado do arquivo continua valendo |
| Wayback Machine "HTTP 429" | Limite de consultas do serviço | Espere alguns minutos e reduza a frequência |
| "Tempo esgotado" | Consulta grande ou serviço lento | Aumente `--wayback-timeout` ou reduza `--wayback-limit` |
| Muitas "fora do escopo" | Subdomínios não incluídos | Use `--subdomains` se eles fizerem parte do escopo |
| "o limite de N linhas foi atingido" | Há mais URLs arquivadas | Aumente `--wayback-limit` (até 50000) |

## 9. O que a ferramenta não faz

- Não acessa, não testa e não baixa nenhuma das URLs encontradas.
- Não faz crawling, não resolve links relativos e não executa JavaScript.
- Não confirma vulnerabilidades: caminhos de interesse são pistas.
- Não mostra valores de parâmetros sensíveis, nem mesmo com uma opção.
- Não usa chave de API nem serviços pagos.

## 10. Limites de segurança embutidos

- nenhum tráfego de rede sem `--wayback`; com ele, uma única consulta HTTPS com TLS validado e redirecionamento só
  para `archive.org`;
- arquivo de entrada até 16 MiB, sem seguir link simbólico e sem bloquear em FIFO;
- até 200 mil candidatas por fonte, 50 mil URLs únicas e 2048 caracteres por URL;
- Wayback Machine com até 50 mil linhas, 16 MiB de resposta e 120 segundos;
- valores sensíveis mascarados e credenciais embutidas removidas em todas as saídas;
- caracteres de controle escapados antes de ir ao terminal, ao JSON e ao ATROX;
- exportação em arquivo novo `0600`, sem sobrescrever e nunca dentro da pasta da ferramenta;
- o arquivo de resultado do ATROX é aberto sem seguir links simbólicos e com permissão `0600`.

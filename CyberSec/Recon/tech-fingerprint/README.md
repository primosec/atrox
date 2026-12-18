# ATROX Tech Fingerprint

Ferramenta 08 da lista OSINT do ATROX CyberSec Workbench. Identifica, de forma **autorizada**, as tecnologias de
uma aplicação web: servidor, CDN, hospedagem, proteções, linguagem, frameworks, CMS, bibliotecas JavaScript,
analytics, pagamento e fontes. Cada item vem com a evidência que o sustenta, o grau de confiança e a versão quando
ela está visível.

| Campo | Valor |
| --- | --- |
| Identificador | `recon.tech_fingerprint` |
| Versão | 0.1.0 (alfa) |
| Categoria | `recon` (risco base médio) |
| Linguagem | Python 3.11 ou superior, somente biblioteca padrão |
| Ponto de entrada | `main.py` |
| Perfil sugerido | `host-safe` (sugestão; a aprovação é sempre humana) |
| Resultado estruturado | `[output] format = "json"` (campos na tela de resultado do ATROX) |

## Objetivos

- Responder "o que roda neste site?" com uma única requisição, sem crawling e sem tráfego agressivo.
- Mostrar a evidência de cada conclusão, para que o analista possa conferir em vez de confiar às cegas.
- Apontar versões expostas, que facilitam a busca por vulnerabilidades conhecidas e costumam merecer correção.
- Registrar o que o servidor declara e nenhuma assinatura reconhece (`Server`, `X-Powered-By`, meta `generator`),
  para não perder pistas fora do catálogo.

## Funcionalidades e tráfego de rede

| Etapa | Tráfego | O que faz |
| --- | --- | --- |
| Plano (`--plan`) | nenhum | Mostra a URL normalizada, a requisição e os limites, e sai |
| Requisição | **ativo**, contato direto com o alvo | Um `GET` na URL informada, com `Accept-Encoding: identity` e `Connection: close` |
| Redirecionamentos | **ativo**, mesmo site | Até 3 por padrão (0 a 5), somente para o mesmo site; destinos externos viram observação e não são seguidos |
| Análise | nenhum | Cabeçalhos, cookies (só os nomes), meta tags, scripts, folhas de estilo e HTML comparados com o catálogo local |

"Mesmo site" é o mesmo host, ignorando o prefixo `www.`. Assim `example.com` pode ir para `www.example.com`, mas
nunca para `cdn.outro.com`. Mudança de esquema ou de porta no mesmo site é seguida. Se o redirecionamento sai de
`https` para `http`, a saída registra a observação, porque a página final trafega sem criptografia.

O corpo é lido até o limite (`--max-kb`, padrão 512 KiB). Se a página for maior, a análise usa o trecho lido e a
saída informa isso. Corpos que não são HTML (JSON, imagens) não passam pelo analisador de HTML: só cabeçalhos e
cookies são usados.

O catálogo (`tech_fingerprint/data/signatures.toml`) tem 78 tecnologias escritas para este projeto, em 15
categorias:

| Categoria | Tecnologias |
| --- | --- |
| CMS | WordPress, Drupal, Joomla, Ghost, Wix, Squarespace |
| E-commerce | WooCommerce, Shopify, Magento, PrestaShop |
| Gerador de site | Hugo, Jekyll, Gatsby |
| Servidor web | nginx, OpenResty, Apache HTTP Server, Microsoft IIS, LiteSpeed, Caddy, Envoy, Apache Tomcat, Jetty, Gunicorn, Uvicorn, Werkzeug, Python http.server, Kestrel |
| CDN e proxy | Cloudflare, Amazon CloudFront, Fastly, Akamai, Azure Front Door |
| Cache | Varnish |
| Hospedagem | Vercel, Netlify, GitHub Pages, Heroku, Google Cloud |
| Segurança | Sucuri WAF, Imperva, DDoS-Guard, reCAPTCHA, hCaptcha, Cloudflare Turnstile |
| Linguagem | PHP, Java, Python, Node.js, Ruby |
| Framework de backend | ASP.NET, ASP.NET Core, Express, Django, Laravel, Ruby on Rails |
| Framework de frontend | Next.js, Nuxt, React, Vue.js, Angular, AngularJS, Svelte, Bootstrap |
| Biblioteca JavaScript | jQuery, jQuery UI, Alpine.js, htmx |
| Analytics e marketing | Google Analytics, Google Tag Manager, Hotjar, Matomo, Meta Pixel, Microsoft Clarity, Plausible |
| Pagamento | Stripe, PayPal |
| Fontes e ícones | Font Awesome, Google Fonts |

Algumas tecnologias implicam outras: WordPress implica PHP, Next.js implica React, Apache Tomcat implica Java. As
inferidas aparecem marcadas como "inferida a partir de", com a confiança da tecnologia de origem.

## Estrutura interna

```text
tech-fingerprint/
├── atrox-tool.toml              manifesto lido pelo ATROX (7 parâmetros tipados, [output])
├── main.py                      ponto de entrada
├── tech_fingerprint/
│   ├── domain/                  alvo, página, assinaturas, detecções, resultado, erros
│   ├── application/             opções, portas, plano e FingerprintService
│   ├── analysis/                leitura do HTML (html.parser) e comparação com o catálogo
│   ├── infrastructure/          cliente HTTP (http.client), leitor do catálogo, relógio
│   ├── reports/                 saída em texto, JSON e campos de resultado do ATROX
│   ├── cli/                     argumentos e fluxo da linha de comando
│   ├── data/signatures.toml     catálogo de assinaturas
│   ├── composition.py           montagem das dependências
│   └── api.py                   API pública para uso em Python
└── tests/                       123 testes, todos sem rede
```

As camadas seguem a regra de dependência da Clean Architecture: `domain` não importa nada do projeto,
`application` depende só do domínio e de portas (`typing.Protocol`), e a infraestrutura implementa essas portas.

## Dependências

Nenhuma dependência de execução. HTTP, TLS, HTML e TOML usam somente a biblioteca padrão (`http.client`, `ssl`,
`html.parser`, `tomllib`). O ATROX executa ferramentas com o `python3` do sistema e não instala pacotes, por isso
o `requirements.txt` está vazio.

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

`ALVO` é uma URL `http` ou `https`, ou um domínio. Sem esquema, a ferramenta usa `https://`. Domínios com acento
são convertidos para IDNA (`açaí.com.br` vira `xn--aa-4iaz.com.br`). IPv4 e IPv6 são aceitos (`http://[::1]:8080/`).

| Opção | Efeito |
| --- | --- |
| `--plan` | Mostra a requisição planejada e sai, **sem acessar a rede** |
| `--timeout SEGUNDOS` | Tempo máximo por requisição, 1 a 60 (padrão 10) |
| `--max-kb KIB` | Corpo máximo analisado, 16 a 4096 KiB (padrão 512) |
| `--max-redirects N` | Redirecionamentos dentro do mesmo site, 0 a 5 (padrão 3) |
| `--tls-no-verify` | Aceita certificado TLS inválido; só para laboratório próprio. A saída marca "não validado" |
| `--format text\|json` | Saída padrão legível (padrão) ou JSON puro |
| `--version` | Mostra a versão e sai |

Códigos de saída: `0` análise concluída, `1` página não obtida (rede, TLS, tempo esgotado), `2` entrada inválida,
`3` interrompido (Ctrl+C ou SIGTERM).

Uma página com erro HTTP (403, 404, 500) ainda é analisada e sai com código `0`: o status aparece no resultado,
e páginas de erro costumam revelar o servidor e a CDN. Sem argumentos, a ferramenta mostra a ajuda e não faz
nenhuma requisição.

## Exemplos de uso

```bash
python3 main.py example.com --plan
python3 main.py example.com
python3 main.py https://www.example.com/blog/
python3 main.py http://localhost:3000/ --format=json
python3 main.py https://lab.local/ --tls-no-verify
python3 main.py example.com --timeout 5 --max-kb 128 --max-redirects 0
```

## Exemplo de saída

Saída real contra um site de teste local servido pelo `python3 -m http.server`, com uma página que imita um
WordPress:

```text
ATROX Tech Fingerprint 0.1.0
Alvo: http://127.0.0.1:8765/blog
Requisições planejadas:
  [ativa, contato direto com o alvo] GET http://127.0.0.1:8765/blog: página informada, corpo lido até 512 KiB
  [ativa, contato direto com o alvo] GET mesmo site (127.0.0.1): até 3 redirecionamento(s); destinos fora do site não são seguidos
Use somente em alvos próprios ou com autorização.

Resposta
--------
  URL final         http://127.0.0.1:8765/blog/
  Status HTTP       200 OK
  Redirecionamentos http://127.0.0.1:8765/blog/
  Tipo de conteúdo  text/html
  Corpo analisado   510 bytes
  Certificado TLS   não se aplica (HTTP)
  Duração           0.01 s

Tecnologias identificadas (7)
-----------------------------
  CMS: WordPress 6.4.2 (confiança alta, 100%)
    meta tag generator: WordPress 6.4.2
    script: /wp-includes/js/jquery/jquery.min.js?ver=3.7.1
    link: /wp-content/themes/tema/style.css
    HTML corpo: https://api.w.org/
  Servidor web: Python http.server 3.14.10 (confiança alta, 100%)
    cabeçalho server: SimpleHTTP/0.6 Python/3.14.10
  Linguagem: PHP (confiança alta, 100%)
    inferida a partir de WordPress
  Linguagem: Python (confiança alta, 100%)
    inferida a partir de Python http.server
  Framework de frontend: Bootstrap 5.3.2 (confiança alta, 100%)
    script: https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/js/bootstrap.bundle.min.js
  Biblioteca JavaScript: jQuery 3.7.1 (confiança alta, 100%)
    script: /wp-includes/js/jquery/jquery.min.js?ver=3.7.1
  Fontes e ícones: Google Fonts (confiança alta, 100%)
    link: https://fonts.googleapis.com/css2?family=Inter

Versões expostas
----------------
  WordPress 6.4.2 (via meta tag)
  Python http.server 3.14.10 (via cabeçalho)
  Bootstrap 5.3.2 (via script)
  jQuery 3.7.1 (via script)
  Versões visíveis facilitam a busca por vulnerabilidades conhecidas: avalie ocultá-las.
```

Contra `example.com`, a mesma ferramenta identificou somente Cloudflare (cabeçalhos `server` e `cf-ray`), com o
certificado TLS validado.

## Saída JSON

`--format=json` escreve um único objeto no stdout, com `schema_version` 1:

| Chave | Conteúdo |
| --- | --- |
| `tool` | `id` e `version` da ferramenta |
| `target`, `status` | Alvo informado e `ok` ou `failed` |
| `started_at`, `finished_at`, `duration_seconds` | Datas em UTC (ISO 8601) e duração |
| `tls_verification` | `false` somente com `--tls-no-verify` |
| `plan` | Requisições planejadas, com classe de tráfego e destino |
| `response` | URL pedida e final, status, tipo de conteúdo, bytes analisados, `truncated`, `tls_verified`, redirecionamentos e observações |
| `technologies` | Lista com `name`, `category`, `category_label`, `version`, `version_source`, `confidence`, `evidence` e `implied_by` |
| `unidentified_declarations` | Declarações do servidor sem assinatura correspondente |
| `errors` | Erros de rede ou TLS; vazio quando a página foi obtida |

## Testes

```bash
cd CyberSec/Recon/tech-fingerprint
../../../.venv/bin/pytest
../../../.venv/bin/ruff check .
../../../.venv/bin/ruff format --check .
../../../.venv/bin/mypy
```

São 123 testes, todos sem rede: uma fixture automática bloqueia `connect`, `sendto`, `create_connection` e
`getaddrinfo`. O HTTP é testado com conexões simuladas (redirecionamentos dentro e fora do site, rebaixamento
para HTTP, corpo truncado, corpo lento, charset, cabeçalhos hostis, erros de rede e de TLS). O catálogo real é carregado e validado em todos os testes de detecção, inclusive contra
entradas feitas para provocar regex lenta. `test_manifest.py` valida o manifesto com o leitor real do ATROX e
confere se a versão do código, a do manifesto e a do CHANGELOG são iguais. O CI do repositório roda essas mesmas
verificações a cada push.

## Versionamento

A ferramenta segue o Versionamento Semântico, independente da versão do ATROX. As mudanças ficam no
[CHANGELOG.md](CHANGELOG.md) e as tags têm o formato `tech-fingerprint/vX.Y.Z`.

| Mudança | Versão |
| --- | --- |
| Correção, ou assinatura nova ou ajustada, sem mudar parâmetros nem o JSON | patch (`0.1.1`) |
| Categoria, campo de resultado ou parâmetro novo, compatível com o uso anterior | minor (`0.2.0`) |
| Parâmetro renomeado ou removido, ou mudança incompatível no JSON (`schema_version`) | major (a partir de `1.0.0`) |

Para lançar uma versão, altere a versão em `tech_fingerprint/__init__.py` e em `atrox-tool.toml`, mova as
entradas de "Não lançado" para a nova seção do CHANGELOG e crie a tag. O processo completo está em
[docs/releases.md](../../../docs/releases.md). Mudar o catálogo ou o código do pacote não altera o hash do
`main.py`, então não exige nova aprovação no ATROX. Mudar o `main.py` exige.

## Integração com o ATROX

### Catálogo e execução

```bash
atrox dirs add /home/primo/Documentos/sec/workbench/CyberSec
atrox scan
atrox tools show <id>
atrox tools approve <id>
atrox run <id> --param target=example.com --param plan=true
atrox run <id> --param target=https://www.example.com/
atrox run <id> --param target=http://localhost:3000/ --param max_redirects=0
```

O `<id>` é o número do catálogo exibido por `atrox tools list`. O manifesto declara 7 parâmetros tipados
(`target`, `plan`, `timeout`, `max_kb`, `max_redirects`, `tls_no_verify`, `output_format`), e a interface gráfica
monta o formulário a partir deles.

Ao final da execução, o ATROX mostra os campos do resultado estruturado:

| Campo | Quando aparece |
| --- | --- |
| `Alvo` | Sempre |
| `URL final`, `Status HTTP`, `Tecnologias identificadas` | Página obtida |
| Um campo por categoria (`CMS`, `Servidor web`, `CDN e proxy`, ...) | Quando a categoria tem detecções |
| `Versões expostas`, `Declarações não identificadas` | Quando houver |
| `Certificado TLS` | Somente quando a validação foi desativada |
| `Observações` | Redirecionamento externo não seguido, limite de redirecionamentos, rebaixamento para HTTP, corpo truncado |
| `Situação`, `Erro` | Página não obtida |

O arquivo de resultado só é escrito quando o ATROX define `ATROX_RESULT_FILE`. Ele é aberto com `O_NOFOLLOW` e
permissão `0600`. Uma falha ao escrevê-lo vira aviso no stderr e não altera o código de saída.

Este fluxo foi verificado de ponta a ponta com o ATROX real: varredura do diretório, catalogação sem avisos,
aprovação do perfil `host-safe`, plano sem bloqueios e execução com os campos capturados. Uma execução contra uma
porta fechada terminou como `failed`, código 1, com os campos `Situação` e `Erro`.

### API Python

```python
from tech_fingerprint.api import FingerprintOptions, create_fingerprint_service, parse_target

service = create_fingerprint_service()
target = parse_target("example.com")
options = FingerprintOptions(timeout=5.0, max_redirects=1)
plan = service.plan(target, options)
result = service.fingerprint(target, options)

result.succeeded
[detection.label for detection in result.detections]
result.exposed_versions
```

- `fingerprint` devolve `FingerprintResult` (dataclasses imutáveis), nunca texto. Falha de rede vira
  `result.errors`, não exceção.
- `plan` não acessa a rede e serve para a tela de confirmação.
- O cliente HTTP e o relógio são portas (`typing.Protocol`), então a GUI e os testes podem injetar outros.

## Limitações conhecidas

- Analisa uma única página. Tecnologias usadas só em outras páginas (área logada, checkout) não aparecem.
- Não executa JavaScript. Aplicações que montam tudo no navegador mostram pouco além do framework e da CDN.
- Não calcula hash de favicon nem baixa arquivos adicionais (scripts, CSS, `robots.txt`). É uma escolha para manter
  uma única requisição por execução.
- O catálogo não é exaustivo. O que o servidor declara e nenhuma assinatura reconhece aparece em "Declarações não
  identificadas".
- Assinaturas são indícios, não prova: cabeçalhos podem ser falsificados ou removidos, e um tema pode carregar
  arquivos de outra tecnologia. Confira a evidência antes de usar a conclusão num relatório.
- A versão exibida é a primeira encontrada. Versões em parâmetros `?ver=` às vezes refletem o tema, não a
  biblioteca.
- Sem suporte a proxy HTTP, autenticação ou cookies de sessão: só páginas públicas.

## Considerações de segurança

- Use somente em alvos próprios ou com autorização por escrito. A requisição é ativa, toca o alvo diretamente e
  aparece nos logs dele.
- Nenhuma operação de rede acontece sem alvo. `--plan` mostra tudo antes.
- O certificado TLS é validado por padrão. Desativar exige `--tls-no-verify`, e a saída e o resultado no ATROX
  marcam "não validado".
- Redirecionamentos para outros sites nunca são seguidos, o que evita que o alvo leve a ferramenta a um terceiro.
- Sem `shell`, sem `subprocess`, sem `eval`. Argumentos validados (`argparse`, IDNA, `ipaddress`, faixas).
- Limites: tempo por requisição, corpo máximo, 100 cabeçalhos de até 1024 caracteres, 500 elementos de cada tipo no
  HTML, atributos até 2048 caracteres, padrões do catálogo até 300 caracteres.
- Todo texto externo (cabeçalhos, meta tags, URLs, versões) tem caracteres de controle escapados antes de ir para o
  terminal, o JSON ou o ATROX.
- Valores de cookies nunca são lidos nem exibidos: só os nomes entram na análise.
- Nenhuma credencial ou token é usado ou armazenado.

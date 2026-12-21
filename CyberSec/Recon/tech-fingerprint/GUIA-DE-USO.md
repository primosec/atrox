# Guia de uso do ATROX Tech Fingerprint

Este guia explica para que serve o ATROX Tech Fingerprint, o que ele faz, como usar e como ler o resultado.
Detalhes de arquitetura, testes e integração estão no [README.md](README.md).

## 1. Para que serve

O Tech Fingerprint responde a uma pergunta comum no início de um teste autorizado, de uma auditoria ou de um
inventário: **que tecnologias esta aplicação web usa?**

Com uma única requisição, ele aponta:

- o servidor web e o que está na frente dele (CDN, proxy, cache, WAF);
- onde a aplicação está hospedada, quando isso aparece nos cabeçalhos;
- a linguagem e os frameworks de backend e de frontend;
- o CMS ou a plataforma de e-commerce;
- bibliotecas JavaScript, analytics, pagamento e fontes;
- as versões que estão visíveis para qualquer visitante.

Usos típicos:

| Situação | O que o resultado ajuda a decidir |
| --- | --- |
| Início de um pentest autorizado | Quais testes fazem sentido (WordPress pede uma abordagem, Django outra) |
| Inventário dos sites da empresa | Quais sites rodam um CMS ou uma biblioteca que precisa de atualização |
| Revisão de exposição | Quais versões estão públicas e deveriam ser ocultadas |
| Conferência após uma mudança | Se a CDN ou o WAF realmente estão na frente do site |

O resultado é um **indício com evidência**, não uma prova. Cada tecnologia vem com o trecho que a identificou,
para que você confira antes de levar a conclusão a um relatório.

## 2. Antes de começar

**Autorização.** Use somente em alvos próprios ou com autorização por escrito. A requisição é **ativa**: ela
conecta direto no servidor do alvo e aparece nos logs dele, como a visita de um navegador.

**O que a ferramenta faz na rede.** Exatamente isto, e nada além:

| Etapa | Classe de tráfego | Detalhe |
| --- | --- | --- |
| Validar o alvo e montar o plano | local, sem rede | Sempre |
| Um `GET` na URL informada | ativa, contato direto com o alvo | Corpo lido até 512 KiB (ajustável) |
| Seguir redirecionamentos | ativa, contato direto com o alvo | Até 3 (ajustável de 0 a 5), só dentro do mesmo site |

A ferramenta não faz crawling, não testa caminhos, não tenta senhas, não varre portas e não explora nada.

**Requisitos.** Python 3.11 ou superior e acesso de rede ao alvo. Não há pacotes para instalar.

## 3. Primeiro passo recomendado: ver o plano

Antes de tocar no alvo, peça o plano. Ele mostra a URL normalizada e as requisições, **sem acessar a rede**:

```bash
python3 main.py exemplo.com.br --plan
```

Saída real:

```text
ATROX Tech Fingerprint 0.2.0
Alvo: https://exemplo.com.br/
Requisições planejadas:
  [ativa, contato direto com o alvo] GET https://exemplo.com.br/: página informada, corpo lido até 512 KiB; certificado TLS validado
  [ativa, contato direto com o alvo] GET mesmo site (exemplo.com.br): até 3 redirecionamento(s); destinos fora do site não são seguidos
Use somente em alvos próprios ou com autorização.
```

Repare que, sem esquema, o alvo vira `https://`. Para um site só em HTTP, informe `http://` explicitamente. Sem
`--plan`, a saída em texto mostra esse mesmo plano no início, antes da requisição.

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

`<id>` é o número que o `atrox tools list` mostra para o ATROX Tech Fingerprint. A aprovação associa o perfil
`host-safe` e fixa o hash do `main.py`. Se o arquivo mudar, o ATROX exige nova revisão.

Execuções:

```bash
atrox run <id> --param target=example.com --param plan=true
atrox run <id> --param target=example.com
atrox run <id> --param target=https://www.example.com/blog/
atrox run <id> --param target=http://localhost:3000/ --param max_redirects=0
atrox run <id> --param target=https://lab.local/ --param tls_no_verify=true
atrox run <id> --param target=example.com --param output_format=json
```

O ATROX mostra os argumentos montados e pede confirmação antes de executar. Ao final, além da saída, ele mostra o
painel **Resultado** com os campos estruturados (seção 6.4).

### 4.2 Pela interface gráfica do ATROX

1. Em Ferramentas, selecione **ATROX Tech Fingerprint** (categoria Recon).
2. Na primeira vez, use **Revisar e aprovar** e confirme o perfil `host-safe`.
3. Ao executar, a revisão de execução mostra um formulário montado a partir do manifesto:

| Campo no formulário | Parâmetro | Observação |
| --- | --- | --- |
| Alvo (URL http/https ou domínio) | `target` | Obrigatório |
| Somente mostrar a requisição planejada (sem rede) | `plan` | Recomendado na primeira execução |
| Tempo máximo da requisição (segundos) | `timeout` | 1 a 60, padrão 10 |
| Tamanho máximo do corpo analisado (KiB) | `max_kb` | 16 a 4096, padrão 512 |
| Redirecionamentos seguidos dentro do mesmo site | `max_redirects` | 0 a 5, padrão 3 |
| Aceitar certificado TLS inválido (somente laboratório próprio) | `tls_no_verify` | Fica registrado no resultado |
| Formato da saída | `output_format` | `text` (padrão) ou `json` |

4. Revise os argumentos exibidos e confirme. A saída e os campos do resultado ficam no histórico de execuções.

## 5. Como usar direto, sem o ATROX

```bash
cd /home/primo/Documentos/sec/workbench/CyberSec/Recon/tech-fingerprint
python3 main.py --help
python3 main.py ALVO [opções]
```

### Receitas

| Objetivo | Comando |
| --- | --- |
| Ver o que vai acontecer, sem rede | `python3 main.py example.com --plan` |
| Análise padrão | `python3 main.py example.com` |
| Uma página específica | `python3 main.py https://www.example.com/loja/` |
| Aplicação local em desenvolvimento | `python3 main.py http://localhost:3000/` |
| Laboratório com certificado autoassinado | `python3 main.py https://lab.local/ --tls-no-verify` |
| Só a primeira resposta, sem redirecionar | `python3 main.py example.com --max-redirects 0` |
| Alvo lento | `python3 main.py example.com --timeout 30` |
| Página pesada | `python3 main.py example.com --max-kb 2048` |
| Resultado para outro programa | `python3 main.py example.com --format=json > resultado.json` |
| Contar tecnologias no JSON | `python3 main.py example.com --format=json \| python3 -c "import json,sys; print(len(json.load(sys.stdin)['technologies']))"` |

## 6. Como ler o resultado

### 6.1 Seções da saída em texto

| Seção | Conteúdo |
| --- | --- |
| Plano | Alvo normalizado e requisições, com a classe de tráfego |
| Resposta | URL final, status HTTP, redirecionamentos seguidos, tipo de conteúdo, bytes analisados, estado do certificado TLS e duração |
| Tecnologias identificadas | Cada tecnologia com categoria, versão, confiança e evidências |
| Versões expostas | As versões visíveis, com a fonte de onde vieram |
| Declarações não identificadas | O que o servidor declarou e nenhuma assinatura reconheceu |
| Observações | Redirecionamentos não seguidos, rebaixamento para HTTP, corpo truncado, TLS não validado, erros |

Exemplo real, contra um site de teste local que imita um WordPress:

```text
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

### 6.2 Evidências

Cada linha abaixo de uma tecnologia diz **onde** ela foi vista:

| Fonte | Significado |
| --- | --- |
| `cabeçalho NOME` | Valor de um cabeçalho da resposta, como `server` ou `x-powered-by` |
| `cookie` | Nome de um cookie definido pela resposta (o valor nunca é lido) |
| `meta tag NOME` | Conteúdo de uma meta tag, como `generator` |
| `script` | Endereço de um `<script src>` |
| `link` | Endereço de um `<link href>` (folhas de estilo, fontes, ícones) |
| `HTML corpo` | Trecho encontrado no HTML da página |

Mais de uma evidência para a mesma tecnologia aumenta a segurança da conclusão. Uma evidência isolada num trecho
de HTML ou num nome de arquivo é a mais fácil de enganar.

### 6.3 Confiança e tecnologias inferidas

| Confiança | Faixa | Como interpretar |
| --- | --- | --- |
| alta | 100% | Assinatura específica, como um cabeçalho próprio da tecnologia |
| média | 50% a 99% | Indício forte, mas que outra tecnologia pode produzir |
| baixa | abaixo de 50% | Indício fraco; confirme antes de usar |

Algumas tecnologias levam a outras: WordPress roda em PHP, Next.js usa React, Apache Tomcat roda em Java. Essas
aparecem como "inferida a partir de", com a confiança da tecnologia de origem. Não houve evidência direta delas
na página.

### 6.4 Campos do resultado no ATROX

Pelo ATROX, a execução também gera campos estruturados, mostrados no painel **Resultado** e no histórico:

| Campo | Exemplo real |
| --- | --- |
| Alvo | `http://127.0.0.1:8765/blog/` |
| URL final | `http://127.0.0.1:8765/blog/` |
| Status HTTP | `200` |
| Tecnologias identificadas | `7` |
| CMS | `WordPress 6.4.2` |
| Servidor web | `Python http.server 3.14.10` |
| Linguagem | `PHP, Python` |
| Framework de frontend | `Bootstrap 5.3.2` |
| Biblioteca JavaScript | `jQuery 3.7.1` |
| Fontes e ícones | `Google Fonts` |
| Versões expostas | `WordPress 6.4.2, Python http.server 3.14.10, Bootstrap 5.3.2, jQuery 3.7.1` |

Quando a página não é obtida, aparecem `Situação` (`página não obtida`) e `Erro` com o motivo. Quando a validação
TLS foi desativada, aparece `Certificado TLS` com `não validado (--tls-no-verify)`.

### 6.5 Declarações não identificadas

Se o servidor manda `Server`, `X-Powered-By`, `X-Generator`, `X-AspNet-Version`, `X-AspNetMvc-Version` ou a meta
`generator` com um valor que nenhuma assinatura reconhece, o valor aparece nesta seção. Ela existe para que nada
declarado se perca por falta de assinatura: vale a pena ler e, se for algo recorrente, propor uma assinatura nova.

### 6.6 Versões expostas

Uma versão visível não é uma vulnerabilidade por si só, mas facilita a busca por falhas conhecidas daquela versão.
Na correção, o caminho costuma ser remover o número do cabeçalho `Server`, desligar o `X-Powered-By` e tirar a meta
`generator`. Lembre que versões em parâmetros `?ver=` às vezes refletem o tema ou o plugin, não a biblioteca.

## 7. Códigos de saída

| Código | Significado |
| --- | --- |
| `0` | Análise concluída. Vale também para respostas 403, 404 ou 500, que são analisadas normalmente |
| `1` | Página não obtida: DNS, conexão recusada, tempo esgotado ou certificado TLS inválido |
| `2` | Entrada inválida: alvo ou opção fora do formato ou da faixa |
| `3` | Interrompido com Ctrl+C ou SIGTERM |

## 8. Problemas comuns

| Sintoma | Causa provável | O que fazer |
| --- | --- | --- |
| "Certificado TLS de ... inválido" | Certificado vencido, autoassinado ou de outro nome | Em produção, isso já é um achado. Em laboratório próprio, use `--tls-no-verify` |
| "Tempo esgotado na comunicação com ..." | Alvo lento ou filtrando a conexão | Aumente `--timeout`; confira se o alvo está acessível no navegador |
| "Falha de comunicação com ...: Name or service not known" | Domínio não resolve | Confira a grafia e o DNS |
| "Falha de comunicação com ...: Connection refused" | Nada escutando na porta | Confira a porta e o esquema (`http` ou `https`) |
| "Redirecionamento para ... não foi seguido: fora do site do alvo" | O site manda para outro domínio | Rode de novo com o destino como alvo, se ele também estiver autorizado |
| "Limite de N redirecionamento(s) atingido" | Cadeia longa de redirecionamentos | Aumente `--max-redirects` (até 5) ou informe a URL final |
| "Corpo analisado parcialmente" | Página maior que `--max-kb` | Normalmente não muda o resultado; aumente `--max-kb` se faltar algo |
| Poucas tecnologias numa aplicação moderna | Conteúdo montado por JavaScript no navegador | Limitação conhecida: a ferramenta não executa JavaScript |
| Código 2 ao iniciar | Alvo ou opção inválida | Leia a mensagem; `python3 main.py --help` lista as opções |

## 9. O que a ferramenta não faz

- Não visita outras páginas do site nem baixa scripts, CSS ou `robots.txt`.
- Não executa JavaScript.
- Não calcula hash de favicon.
- Não faz login nem envia cookies, e não usa proxy.
- Não confirma vulnerabilidades: aponta versões expostas para que você verifique por conta própria.

## 10. Limites de segurança embutidos

A ferramenta se limita por conta própria para não sobrecarregar o alvo nem a máquina que roda a análise:

- uma requisição por execução, mais no máximo 5 redirecionamentos (3 por padrão), sempre dentro do mesmo site;
- 10 s por requisição (ajustável de 1 a 60);
- corpo limitado a 512 KiB por padrão (ajustável de 16 a 4096), lido parcialmente quando passa do limite;
- até 100 cabeçalhos e 500 elementos de cada tipo no HTML;
- validação de certificado sempre ligada; desligar exige `--tls-no-verify` e o resultado registra isso;
- redirecionamento de HTTPS para HTTP é seguido, mas registrado como observação;
- caracteres de controle de qualquer texto do alvo são escapados antes de chegar ao terminal ou ao ATROX.

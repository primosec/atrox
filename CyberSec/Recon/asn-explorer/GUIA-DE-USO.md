# Guia de uso do ATROX ASN Explorer

Este guia explica para que serve o ATROX ASN Explorer, o que ele faz, como usar e como ler o resultado.
Detalhes de arquitetura, testes e integração estão no [README.md](README.md).

## 1. Para que serve

Toda rede na internet é anunciada por um sistema autônomo (AS), identificado por um número (ASN). O ASN Explorer
responde, para um ASN ou para o ASN por trás de um IP: **de quem é esta rede, como ela aparece na internet e com
quem ela se conecta?**

Ele mostra:

- o registro do ASN: nome, organização, país, datas e contato de abuso;
- se o ASN está anunciado no BGP e por quem;
- os prefixos IPv4 e IPv6 que ele anuncia e quanto espaço de endereços isso representa;
- os vizinhos BGP, isto é, as redes que aparecem ao lado dele nos caminhos de roteamento.

Usos típicos:

| Situação | O que o resultado ajuda a decidir |
| --- | --- |
| Investigação de um IP suspeito nos logs | De qual provedor ele é e para qual e-mail reportar o abuso |
| Mapeamento de superfície autorizado | Quais faixas de endereço uma organização anuncia, para definir o escopo |
| Inventário da própria empresa | Se os prefixos anunciados batem com os que deveriam estar no ar |
| Análise de dependência de rede | Por quais provedores de trânsito a rede provavelmente sai para a internet |

Os dados de registro são declarados pelo dono do ASN ao registro regional. Os de roteamento são medidos pelo
RIPE NCC. Os dois podem divergir, e a divergência às vezes é o achado.

## 2. Antes de começar

**O alvo nunca é contatado.** A ferramenta só consulta serviços públicos. Mesmo assim, esses serviços registram a
consulta e ficam sabendo qual ASN ou IP foi pesquisado. Use em pesquisa legítima e autorizada.

**O que a ferramenta faz na rede.** Exatamente isto, e nada além:

| Etapa | Destino | Quando |
| --- | --- | --- |
| Validar o alvo e montar o plano | nenhum, sem rede | Sempre |
| Origem do IP | RIPEstat (`stat.ripe.net`) | Só quando o alvo é um IP |
| Diretório RDAP | IANA (`data.iana.org`) | Sempre, uma vez por execução |
| Registro do ASN | RDAP do registro regional ou nacional indicado pela IANA | Sempre |
| Anúncio, prefixos e vizinhos | RIPEstat (`stat.ripe.net`) | Sem `--registry-only` |

Tudo por HTTPS com certificado validado. A ferramenta não faz varredura, traceroute, ping nem sessão BGP.

**Requisitos.** Python 3.11 ou superior e acesso HTTPS à internet. Não há pacotes para instalar.

## 3. Primeiro passo recomendado: ver o plano

O plano mostra cada consulta que seria feita, **sem acessar a rede**:

```bash
python3 main.py 193.0.6.139 --plan
```

Saída real:

```text
ATROX ASN Explorer 0.1.0
Alvo: 193.0.6.139
Consultas planejadas:
  [passiva, terceiros; o alvo não é contatado] RIPEstat (RIPE NCC): GET https://stat.ripe.net/data/network-info/data.json?resource=193.0.6.139&sourceapp=atrox-asn-explorer (ASN de origem e prefixo do endereço no BGP)
  [passiva, terceiros; o alvo não é contatado] IANA: GET https://data.iana.org/rdap/asn.json (diretório RDAP de ASN, indica o registro regional responsável)
  [passiva, terceiros; o alvo não é contatado] RDAP do registro regional (RIR): GET servidor indicado pela IANA, caminho autnum/<ASN de origem> (registro do ASN: nome, organização, país, datas e contato de abuso)
  [passiva, terceiros; o alvo não é contatado] RIPEstat (RIPE NCC): GET https://stat.ripe.net/data/as-overview/data.json para o ASN de origem (detentor e situação do anúncio no BGP)
  [passiva, terceiros; o alvo não é contatado] RIPEstat (RIPE NCC): GET https://stat.ripe.net/data/announced-prefixes/data.json para o ASN de origem (prefixos IPv4 e IPv6 anunciados nas últimas duas semanas)
  [passiva, terceiros; o alvo não é contatado] RIPEstat (RIPE NCC): GET https://stat.ripe.net/data/asn-neighbours/data.json para o ASN de origem (vizinhos observados nos caminhos BGP coletados pelo RIPE RIS)
Consultas somente a fontes públicas; o alvo não é contatado. Use em pesquisa legítima e autorizada.
```

Com um IP, o ASN só é conhecido depois da primeira consulta, por isso o plano mostra "ASN de origem" no lugar do
número. Sem `--plan`, a saída em texto mostra esse mesmo plano no início, antes do resultado.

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

`<id>` é o número que o `atrox tools list` mostra para o ATROX ASN Explorer. A aprovação associa o perfil
`host-safe` e fixa o hash do `main.py`. Se o arquivo mudar, o ATROX exige nova revisão.

Execuções:

```bash
atrox run <id> --param target=AS13335 --param plan=true
atrox run <id> --param target=AS13335
atrox run <id> --param target=1.1.1.1
atrox run <id> --param target=28573 --param registry_only=true
atrox run <id> --param target=AS3333 --param max_prefixes=200 --param max_neighbours=50
atrox run <id> --param target=AS3333 --param output_format=json
```

O ATROX mostra os argumentos montados e pede confirmação antes de executar. Ao final, além da saída, ele mostra o
painel **Resultado** com os campos estruturados (seção 6.4).

### 4.2 Pela interface gráfica do ATROX

1. Em Ferramentas, selecione **ATROX ASN Explorer** (categoria Recon).
2. Na primeira vez, use **Revisar e aprovar** e confirme o perfil `host-safe`.
3. Ao executar, a revisão de execução mostra um formulário montado a partir do manifesto:

| Campo no formulário | Parâmetro | Observação |
| --- | --- | --- |
| Alvo (ASN ou IP público) | `target` | Obrigatório |
| Somente mostrar as consultas planejadas (sem rede) | `plan` | Recomendado na primeira execução |
| Consultar só o registro RDAP (sem roteamento) | `registry_only` | Exige ASN como alvo |
| Tempo máximo por consulta (segundos) | `timeout` | 1 a 45, padrão 20 |
| Prefixos listados (as contagens são sempre totais) | `max_prefixes` | 0 a 10000, padrão 30 |
| Vizinhos BGP listados | `max_neighbours` | 0 a 1000, padrão 15 |
| Formato da saída | `output_format` | `text` (padrão) ou `json` |

4. Revise os argumentos exibidos e confirme. A saída e os campos do resultado ficam no histórico de execuções.

## 5. Como usar direto, sem o ATROX

```bash
cd /home/primo/Documentos/sec/workbench/CyberSec/Recon/asn-explorer
python3 main.py --help
python3 main.py ALVO [opções]
```

### Receitas

| Objetivo | Comando |
| --- | --- |
| Ver o que vai acontecer, sem rede | `python3 main.py AS13335 --plan` |
| Análise completa de um ASN | `python3 main.py AS13335` |
| Descobrir de quem é um IP | `python3 main.py 1.1.1.1` |
| Só o registro, mais rápido | `python3 main.py 28573 --registry-only` |
| Só os números, sem listas | `python3 main.py AS13335 --max-prefixes 0 --max-neighbours 0` |
| Exportar todos os prefixos | `python3 main.py AS3333 --format=json --max-prefixes 10000 > as3333.json` |
| Fonte lenta | `python3 main.py AS13335 --timeout 45` |

## 6. Como ler o resultado

### 6.1 Seções da saída em texto

| Seção | O que mostra |
| --- | --- |
| Resumo | Alvo, prefixo e ASN de origem (com alvo IP), ASN explorado e duração |
| Registro (RDAP) | Registro que respondeu, identificador, nome, organização, descrição, país, faixa, tipo de alocação, situação, datas, contato de abuso e servidor WHOIS |
| Anúncio no BGP (RIPEstat) | Detentor, se está anunciado e o bloco da IANA de onde o número veio |
| Prefixos anunciados | Período, contagem IPv4 e IPv6, espaço de endereços, prefixos retirados no período e a lista |
| Vizinhos BGP | Contagem por posição e os vizinhos de maior força |
| Observações | Erros por seção, MOAS, IP sem anúncio, roteamento não consultado |
| Fontes | Cada URL consultada, inclusive a do registro que respondeu depois de redirecionamentos |

Linhas sem valor na fonte são omitidas. Por exemplo, o ARIN não informa país no registro do ASN.

### 6.2 Registro

- **Registro regional**: quem respondeu de fato. Pode ser um RIR (ARIN, RIPE NCC, APNIC, LACNIC, AFRINIC) ou um
  registro nacional (NIC.br, JPNIC, KRNIC).
- **Organização**: a entidade registrante do tipo organização. Quando o registro não a informa assim (comum na
  APNIC), aparece "não informada" e vale ler a **Descrição do registro**, que é texto livre do próprio dono.
- **Contato de abuso**: o e-mail publicado para reportar spam, ataques e outros incidentes que partem daquela rede.
- **Faixa registrada**: aparece só quando o registro cobre vários ASNs de uma vez.

Nomes de pessoas (contatos técnicos e administrativos) existem no RDAP, mas a ferramenta não os extrai.

### 6.3 Prefixos e vizinhos

- **Espaço anunciado** soma os prefixos sem contar duas vezes os que se sobrepõem. IPv6 é contado em blocos /48,
  o menor tamanho normalmente aceito no BGP.
- **Retirados no período**: prefixos que estiveram no ar nas últimas duas semanas, mas não estavam no fim do
  período. Podem indicar mudança de rede, migração ou anúncio indevido que foi corrigido.
- **Posição dos vizinhos**: "à esquerda" é a rede que aparece entre o ASN e os coletores, normalmente um provedor de
  trânsito ou um par; "à direita" costuma ser cliente. "Incerta" é quando os dados não permitem dizer.
- **Força** é quanto aquela adjacência aparece nos dados do RIPE RIS. **Pares RIS** é quantos pontos de coleta a
  viram, em IPv4 e IPv6. Quanto maior, mais certa a relação.

### 6.4 Campos do resultado no ATROX

Pelo ATROX, a execução também gera campos estruturados, mostrados no painel **Resultado** e no histórico. Exemplo
real com `AS3333`, `max_prefixes=4` e `max_neighbours=4`:

| Campo | Exemplo real |
| --- | --- |
| Alvo | `AS3333` |
| ASN | `AS3333` |
| Nome | `RIPE-NCC-AS` |
| Organização | `Reseaux IP Europeens Network Coordination Centre (RIPE NCC)` |
| Registro regional | `RIPE NCC` |
| Registrado em | `2002-08-13` |
| Última alteração | `2026-12-07` |
| Contato de abuso | `abuse@ripe.net` |
| Detentor (BGP) | `RIPE-NCC-AS Reseaux IP Europeens Network Coordination Centre (RIPE NCC)` |
| Anunciado no BGP | `sim` |
| Prefixos anunciados | `6 IPv4, 2 IPv6` |
| Espaço anunciado | `4.608 endereços IPv4, 17 blocos IPv6 /48` |
| Prefixos | `193.0.0.0/21, 193.0.10.0/23, 193.0.12.0/23, 193.0.18.0/23` |
| Vizinhos BGP | `48 à esquerda, 2 à direita, 865 incertos` |
| Principais vizinhos | `AS6939 (esquerda), AS3320 (esquerda), AS1103 (esquerda), AS6762 (esquerda)` |

Com alvo IP, aparecem também `Prefixo do IP` e `ASN de origem`. Quando nada é obtido, aparece `Situação` com
`nenhum dado obtido`, e falhas de seção aparecem em `Erros`.

## 7. Códigos de saída

| Código | Significado |
| --- | --- |
| `0` | Dados obtidos. Vale também quando alguma seção falhou e outras trouxeram dados |
| `1` | Nenhum dado obtido: todas as fontes falharam, a origem do IP falhou ou o IP não está anunciado |
| `2` | Entrada inválida: alvo ou opção fora do formato ou da faixa |
| `3` | Interrompido com Ctrl+C ou SIGTERM |

## 8. Problemas comuns

| Sintoma | Causa provável | O que fazer |
| --- | --- | --- |
| "ASxxxx é uso privado (RFC 6996)" ou "reservado" | Número que não existe na internet pública | Confira o número; ASNs privados só existem dentro de uma rede |
| "não é roteável publicamente" | IP privado, de loopback ou de link local | Informe um IP público |
| "Domínios não são aceitos" | O alvo é um nome | Use o ATROX Recon para obter os IPs e o ASN de cada um |
| "Para alvo IP o ASN de origem vem do RIPEstat" | `--registry-only` com alvo IP | Tire a opção ou informe o ASN |
| "não aparece anunciado no BGP" | IP sem rota anunciada | Pode ser espaço reservado ou fora do ar; consulte o ASN do bloco pelo Recon |
| "Redirecionamento para servidor fora da lista confiável" | Um registro mandou a consulta para um domínio desconhecido | Anote o domínio; se ele for de um registro legítimo, ele precisa entrar na lista da ferramenta |
| "limitou a taxa de consultas (HTTP 429)" | Muitas consultas em sequência | Espere alguns minutos |
| "Tempo esgotado" em Prefixos ou Vizinhos | ASN muito grande, resposta lenta do RIPEstat | Aumente `--timeout` (até 45) |
| Organização "não informada" | Registro da APNIC ou de NIR asiático | Leia a Descrição do registro |

## 9. O que a ferramenta não faz

- Não contata o alvo de nenhuma forma: sem ping, traceroute, varredura de portas ou sessão BGP.
- Não aceita domínio nem prefixo como alvo.
- Não consulta WHOIS pela porta 43, IRR (políticas de roteamento) nem RPKI.
- Não mostra o nome dos vizinhos, só o número do ASN.
- Não extrai nomes de pessoas do registro.

## 10. Limites de segurança embutidos

- só HTTPS, com certificado sempre validado;
- redirecionamentos só para domínios de registros conhecidos, no máximo 3;
- 20 s por consulta por padrão (ajustável de 1 a 45), contando a leitura da resposta;
- respostas limitadas a 1 MiB (RDAP), 256 KiB (consultas curtas) e 16 MiB (listas de prefixos e vizinhos);
- no máximo 100 mil prefixos, 20 mil vizinhos e 100 entidades RDAP lidas;
- caracteres de controle de qualquer texto das fontes são escapados antes de chegar ao terminal ou ao ATROX;
- o arquivo de resultado do ATROX é aberto sem seguir links simbólicos e com permissão `0600`.

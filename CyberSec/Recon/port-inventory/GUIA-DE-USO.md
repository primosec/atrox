# Guia de uso do ATROX Port Inventory

Este guia explica para que serve o ATROX Port Inventory, o que ele faz, como usar e como ler o resultado.
Detalhes de arquitetura, testes e integração estão no [README.md](README.md).

## 1. Para que serve

Cada serviço de rede escuta em uma porta. O Port Inventory tenta se conectar a uma lista de portas de um computador ou
de uma rede sua e responde: **o que está aberto, o que costuma rodar ali e o que merece atenção?**

| Situação | O que o resultado ajuda a decidir |
| --- | --- |
| Montagem de laboratório | Se as máquinas virtuais expõem só o que deveriam |
| Inventário da própria rede | Quais equipamentos têm painel web, compartilhamento ou acesso remoto aberto |
| Depois de mudar o firewall | Se a regra fechou mesmo a porta |
| Revisão de um servidor | Se banco de dados, Redis ou Docker ficaram acessíveis pela rede |

## 2. Antes de começar

**Esta ferramenta contata o alvo.** Ela abre conexões TCP de verdade, que aparecem nos logs e podem gerar alertas. Use
somente em equipamentos seus ou com autorização por escrito do dono. Em rede de empresa, avise a equipe responsável.

**O que a ferramenta faz na rede.** Exatamente isto, e nada além:

| Etapa | Destino | Quando |
| --- | --- | --- |
| Validar o alvo e montar o plano | nenhum, sem rede | Sempre |
| Resolver o nome | DNS do sistema | Só quando o alvo é um nome |
| Abrir e fechar uma conexão por porta | o alvo | Sem `--plan` |
| Ler o que o serviço enviar sozinho | o alvo | Com `--banner` |

**O que ela aceita como alvo.** Redes privadas e o próprio computador. Um endereço público exige
`--authorized-public`, um por vez e devagar. Redes públicas inteiras, endereços de link local e de metadados de nuvem
são recusados sempre.

**Requisitos.** Python 3.11 ou superior. Não precisa de root, de `nmap` nem de pacotes.

## 3. Primeiro passo recomendado: ver o plano

O plano mostra o tamanho da varredura, **sem acessar a rede**:

```bash
python3 main.py 192.168.1.0/24 --port-set=web --plan
```

Saída real:

```text
ATROX Port Inventory 0.1.0
Plano
-----
  Alvo                    192.168.1.0/24
  Escopo                  laboratório ou rede privada
  Tráfego                 ativa, contato direto com o alvo
  Método                  conexão TCP completa, encerrada em seguida; nenhum dado é enviado
  Hosts                   254
  Portas                  20 (conjunto web): 80-81,443,3000,5000,5601,7001,8000,8008,8080-8081,8088,8443,8888,9000,9090,9443,10000,15672,32400
  Conexões                5.080, no máximo 100 por segundo e 101 simultâneas
  Espera por conexão      1000 ms
  Leitura de banner       não
  Duração estimada        de 51 s a 52 s
  Tráfego ativo: use somente em equipamentos próprios ou com autorização por escrito.
```

Confira principalmente **Alvo**, **Escopo** e **Conexões**. Sem `--plan`, a saída em texto mostra esse mesmo plano no
início, antes do resultado.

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

`<id>` é o número que o `atrox tools list` mostra para o ATROX Port Inventory. A aprovação associa o perfil
`host-safe` e fixa o hash do `main.py`. Se o arquivo mudar, o ATROX exige nova revisão.

Execuções:

```bash
atrox run <id> --param target=192.168.1.10 --param plan=true
atrox run <id> --param target=192.168.1.10
atrox run <id> --param target=192.168.1.10 --param banner=true
atrox run <id> --param target=192.168.1.0/24 --param port_set=web
atrox run <id> --param target=localhost --param ports=22,80,8000-8100
atrox run <id> --param target=localhost --param output_format=json
```

O ATROX mostra os argumentos montados e pede confirmação antes de executar. Ao final, além da saída, ele mostra o
painel **Resultado** com os campos estruturados (seção 6.4).

### 4.2 Pela interface gráfica do ATROX

1. Em Ferramentas, selecione **ATROX Port Inventory** (categoria Recon).
2. Na primeira vez, use **Revisar e aprovar** e confirme o perfil `host-safe`.
3. Ao executar, a revisão de execução mostra um formulário montado a partir do manifesto:

| Campo no formulário | Parâmetro | Observação |
| --- | --- | --- |
| Alvo (IP, rede privada até /24 ou nome de host) | `target` | Obrigatório |
| Somente mostrar o plano (sem rede) | `plan` | Recomendado na primeira execução |
| Conjunto de portas | `port_set` | `common` (padrão), `web`, `database`, `remote` ou `system` |
| Portas específicas (substitui o conjunto) | `ports` | Por exemplo `22,80,8000-8100` |
| Conexões por segundo | `rate` | 1 a 500, padrão 100 |
| Espera por conexão (milissegundos) | `timeout_ms` | 100 a 2000, padrão 1000 |
| Ler o banner que o serviço enviar sozinho | `banner` | Ajuda a confirmar o serviço |
| Tenho autorização por escrito para este endereço público | `authorized_public` | Deixe desmarcado em rede privada |
| Formato da saída | `output_format` | `text` (padrão) ou `json` |

4. Revise os argumentos exibidos e confirme. A saída e os campos do resultado ficam no histórico de execuções.

## 5. Como usar direto, sem o ATROX

```bash
cd /home/primo/Documentos/sec/workbench/CyberSec/Recon/port-inventory
python3 main.py --help
python3 main.py ALVO [opções]
```

### Receitas

| Objetivo | Comando |
| --- | --- |
| Ver o que vai acontecer, sem rede | `python3 main.py 192.168.1.10 --plan` |
| Portas mais comuns de uma máquina | `python3 main.py 192.168.1.10` |
| O mesmo, com o que os serviços dizem de si | `python3 main.py 192.168.1.10 --banner` |
| Painéis web na rede | `python3 main.py 192.168.1.0/24 --port-set=web` |
| Bancos de dados expostos na rede | `python3 main.py 192.168.1.0/24 --port-set=database` |
| Conferir uma regra de firewall | `python3 main.py 192.168.1.10 --ports=3306` |
| Todas as portas do próprio computador | `python3 main.py localhost --ports=1-30000 --rate=500` e depois as faixas seguintes |
| Equipamento frágil ou antigo | `python3 main.py 192.168.1.50 --rate=5` |
| Guardar para comparar depois | `python3 main.py 192.168.1.10 --format=json > servidor.json` |

## 6. Como ler o resultado

### 6.1 Seções da saída em texto

| Seção | O que mostra |
| --- | --- |
| Plano | O que será testado, antes de começar |
| Resumo | Situação, hosts que responderam, portas abertas, conexões testadas e duração |
| Host | Uma seção por host que respondeu, com as portas abertas e a contagem das demais |
| Pontos de atenção | Portas abertas que costumam dar problema, com o motivo |
| Observações | Endereço usado para o nome, portas não testadas, falhas locais |

### 6.2 Estado das portas

| Estado | O que aconteceu | Leitura |
| --- | --- | --- |
| Aberta | A conexão foi aceita | Há um serviço escutando e acessível de onde você está |
| Fechada | O host recusou a conexão | O host existe, mas nada escuta ali |
| Sem resposta | Nada voltou dentro da espera | Firewall descartando, host desligado ou rede lenta |
| Inalcançável | A rede avisou que não há caminho | Host inexistente na rede local ou sem rota |

O resultado vale **para o ponto da rede de onde você executou**. A mesma porta pode estar aberta de dentro e fechada de
fora.

### 6.3 Serviço, banner e pontos de atenção

- O **serviço** é o mais comum naquela porta, não uma identificação. Use `--banner` para ter um indício melhor.
- O **banner** é o que o próprio serviço diz, e pode ser alterado por quem o administra. Muitos serviços, como os de
  HTTP, só falam depois de receber um pedido e por isso aparecem sem banner.
- Um **ponto de atenção** é um lembrete do que conferir, não uma vulnerabilidade confirmada. Redis aberto, por
  exemplo, pode estar com senha.

### 6.4 Campos do resultado no ATROX

Pelo ATROX, a execução também gera campos estruturados, mostrados no painel **Resultado** e no histórico. Exemplo
real com `localhost` e `banner`, com três servidores de teste na própria máquina:

| Campo | Exemplo real |
| --- | --- |
| Alvo | `localhost` |
| Escopo | `laboratório ou rede privada` |
| Situação | `concluído` |
| Hosts que responderam | `1 de 1` |
| Conexões testadas | `91 de 91` |
| Portas abertas | `3` |
| Abertas | `127.0.0.1:2222 SSH alternativo, 127.0.0.1:6379 Redis, 127.0.0.1:8080 HTTP alternativo ou proxy` |
| Pontos de atenção | `127.0.0.1:6379 Redis: costuma vir sem autenticação por padrão: confira o acesso` |
| Banners | `127.0.0.1:2222 SSH-2.0-OpenSSH_9.9 laboratorio` |
| Observações | `localhost resolvido para 127.0.0.1; não testados: ::1` |

## 7. Códigos de saída

| Código | Significado |
| --- | --- |
| `0` | Inventário feito, mesmo sem porta aberta ou parcial porque o tempo acabou |
| `1` | Nenhuma porta testada com sucesso: nome não resolvido ou falha local de rede |
| `2` | Entrada inválida ou alvo fora do escopo |
| `3` | Interrompido com Ctrl+C ou SIGTERM; o resultado parcial é mostrado |

## 8. Problemas comuns

| Sintoma | Causa provável | O que fazer |
| --- | --- | --- |
| "é um endereço público" | Alvo fora das redes privadas | Confira o alvo; só use `--authorized-public` com autorização por escrito |
| "endereço especial" | Link local, CGNAT, multicast ou reservado | Não há opção para liberar; use o IP privado do equipamento |
| "acima do limite de 30000" | Muitos hosts vezes muitas portas | Use um conjunto menor ou divida a rede |
| "acima do orçamento" | A taxa é baixa para tantas conexões | Aumente `--rate` ou reduza as portas |
| Situação "parcial" | Muitos hosts sem resposta | Reduza `--timeout-ms` em rede local ou divida a rede |
| Nenhum host respondeu | Rede errada, firewall ou máquina desligada | Confira seu IP e teste um host conhecido |
| "aceitou quase todas as portas" | Firewall ou proxy respondendo no lugar do host | Não confie na lista; teste de outro ponto da rede |
| "Falha local ao conectar" | Firewall do seu computador ou limite do sistema | Confira as regras de saída e reduza `--rate` |

## 9. O que a ferramenta não faz

- Não testa UDP.
- Não faz varredura furtiva, não falsifica a origem e não tenta driblar firewall ou detecção.
- Não tenta senha, não explora falha e não envia dados aos serviços.
- Não identifica versão de serviço nem sistema operacional.
- Não aceita redes públicas nem listas de alvos.

## 10. Limites de segurança embutidos

- só redes privadas e o próprio computador por padrão, conferidos no endereço final;
- endereço público: um por vez, com declaração explícita, até 20 conexões por segundo;
- até 256 endereços, 30 mil conexões e 270 segundos por execução;
- até 500 conexões por segundo e 128 simultâneas, com espera máxima de 2 segundos;
- banner limitado a 256 bytes lidos e 160 caracteres mostrados, com caracteres de controle escapados;
- o arquivo de resultado do ATROX é aberto sem seguir links simbólicos e com permissão `0600`.

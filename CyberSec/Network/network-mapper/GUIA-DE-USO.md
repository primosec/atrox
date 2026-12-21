# Guia de uso do ATROX Network Mapper

Este guia explica para que serve o ATROX Network Mapper, o que ele faz, como usar e como ler o resultado.
Detalhes de arquitetura, testes, formato do JSON e integração estão no [README.md](README.md).

## 1. Para que serve

O Network Mapper responde: **quem está ativo nesta rede privada e o que é cada um?** Ele lista os equipamentos que
responderam, com MAC, fabricante ou tipo (máquina virtual, Raspberry Pi, roteador), nome opcional e marcadores de
gateway padrão e deste computador, e desenha um mapa simples da rede.

| Situação | O que o resultado ajuda a decidir |
| --- | --- |
| Inventário da rede de casa ou do laboratório | Se há algum equipamento que você não reconhece |
| Montagem de laboratório | Se as máquinas virtuais e os contêineres estão na rede certa |
| Antes do Port Inventory | Quais hosts vale a pena inventariar em detalhe |
| Depois de trocar o roteador | Se todos os equipamentos voltaram |

## 2. Antes de começar

**Esta ferramenta contata os hosts.** Ela abre conexões TCP de verdade, que podem aparecer em logs e gerar alertas.
Use somente em redes suas ou com autorização por escrito do dono. Em rede de empresa, avise a equipe responsável.

**O que a ferramenta faz na rede.** Exatamente isto, e nada além:

| Etapa | Destino | Quando |
| --- | --- | --- |
| Validar o alvo e montar o plano | nenhum, sem rede | Sempre |
| Descobrir a rede deste computador | nenhum: leitura de `/proc` e consulta à tabela de rotas | Com `--local` |
| Abrir e fechar uma conexão em 7 portas de cada host | os hosts da rede | Sem `--plan` |
| Ler o cache ARP | nenhum: leitura de `/proc/net/arp` | Depois das conexões |
| Pedir o nome reverso dos hosts ativos | o servidor DNS configurado no sistema | Com `--names` |

**O que ela aceita como alvo.** Redes privadas (`10.x`, `172.16.x` a `172.31.x`, `192.168.x`, `fc00::/7`) de até
/22 em IPv4 e o próprio computador (`127.x`, `::1`). Endereços e redes públicas, link local, metadados de nuvem e
CGNAT são recusados sempre; não existe opção para liberar.

**Requisitos.** Python 3.11 ou superior. Não precisa de root, de `nmap` nem de pacotes. O `--local`, o cache ARP e os
marcadores dependem do Linux (`/proc/net`).

## 3. Primeiro passo recomendado: ver o plano

O plano mostra o tamanho do mapeamento, **sem acessar a rede**:

```bash
python3 main.py 192.168.50.0/24 --plan
```

Saída real:

```text
ATROX Network Mapper 0.1.0
Plano
-----
  Alvo                    192.168.50.0/24
  Redes                   192.168.50.0/24
  Escopo                  rede privada ou o próprio computador
  Tráfego                 ativa, contato direto com os hosts da rede
  Método                  conexão TCP completa, encerrada em seguida, sem enviar dados; depois, leitura do cache ARP
  Portas de descoberta    22 SSH, 53 DNS, 80 HTTP, 135 RPC do Windows, 443 HTTPS, 445 SMB, 8080 HTTP alternativo
  Hosts                   254
  Conexões                1.778, no máximo 100 por segundo e 101 simultâneas
  Espera por conexão      1000 ms
  Nomes (PTR)             não
  Duração estimada        de 18 s a 19 s
  Tráfego ativo: use somente em redes próprias ou com autorização por escrito.
```

Para a rede do próprio computador, use `python3 main.py --local --plan`. O plano mostra também qual rede foi
escolhida, por qual interface e gateway, e quais outras redes conectadas ficaram de fora (outra placa de rede,
`docker0`, pontes de contêiner).

Confira principalmente **Alvo**, **Redes** e **Conexões**. Sem `--plan`, a saída em texto mostra esse mesmo plano no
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

`<id>` é o número que o `atrox tools list` mostra para o ATROX Network Mapper. A aprovação associa o perfil
`host-safe` e fixa o hash do `main.py`. Se o arquivo mudar, o ATROX exige nova revisão.

Execuções:

```bash
atrox run <id> --param local=true --param plan=true
atrox run <id> --param local=true
atrox run <id> --param local=true --param names=true
atrox run <id> --param target=192.168.1.0/24
atrox run <id> --param target=10.0.0.0/23 --param rate=200 --param timeout_ms=500
atrox run <id> --param target=192.168.1.0/24 --param output_format=json
```

O ATROX mostra os argumentos montados e pede confirmação antes de executar. Ao final, além da saída, ele mostra o
painel **Resultado** com os campos estruturados (seção 6.4).

### 4.2 Pela interface gráfica do ATROX

1. Em Ferramentas, selecione **ATROX Network Mapper** (categoria Network).
2. Na primeira vez, use **Revisar e aprovar** e confirme o perfil `host-safe`.
3. Ao executar, a revisão de execução mostra um formulário montado a partir do manifesto:

| Campo no formulário | Parâmetro | Observação |
| --- | --- | --- |
| Alvo (rede privada até /22 ou IP privado; vazio com a opção local) | `target` | Deixe vazio se marcar a opção abaixo |
| Mapear a rede deste computador (pela rota padrão) | `local` | Não use junto com um alvo |
| Somente mostrar o plano (sem rede) | `plan` | Recomendado na primeira execução |
| Conexões por segundo | `rate` | 1 a 500, padrão 100 |
| Espera por conexão (milissegundos) | `timeout_ms` | 100 a 2000, padrão 1000 |
| Consultar o nome reverso (PTR) dos hosts ativos | `names` | As consultas vão ao DNS configurado no sistema |
| Formato da saída | `output_format` | `text` (padrão) ou `json` |

4. Revise os argumentos exibidos e confirme. A saída e os campos do resultado ficam no histórico de execuções.

## 5. Como usar direto, sem o ATROX

```bash
cd /home/primo/Documentos/sec/workbench/CyberSec/Network/network-mapper
python3 main.py --help
python3 main.py ALVO [opções]
python3 main.py --local [opções]
```

### Receitas

| Objetivo | Comando |
| --- | --- |
| Ver o que vai acontecer, sem rede | `python3 main.py --local --plan` |
| Mapear a rede deste computador | `python3 main.py --local` |
| O mesmo, com os nomes do DNS local | `python3 main.py --local --names` |
| Mapear uma rede de laboratório | `python3 main.py 192.168.56.0/24` |
| Rede local rápida e confiável | `python3 main.py 192.168.1.0/24 --rate=300 --timeout-ms=300` |
| Rede com equipamentos frágeis | `python3 main.py 192.168.1.0/24 --rate=10` |
| Conferir um único equipamento | `python3 main.py 192.168.1.50` |
| Rede de contêineres do Docker | `python3 main.py 172.17.0.0/24` |
| Guardar para comparar depois | `python3 main.py --local --format=json > rede.json` |

## 6. Como ler o resultado

### 6.1 Seções da saída em texto

| Seção | O que mostra |
| --- | --- |
| Plano | O que será testado, antes de começar |
| Resumo | Situação, hosts ativos, conexões testadas, gateway padrão, este computador, cache ARP e duração |
| Hosts ativos | Tabela com endereço, detecção, MAC, fabricante ou tipo, nome e marcadores |
| Mapa | A rede com o gateway primeiro, depois este computador e os demais hosts |
| Observações | Redes que ficaram de fora, limites atingidos, avisos e falhas locais |

### 6.2 Coluna "Detecção"

| Valor | O que aconteceu | Leitura |
| --- | --- | --- |
| `TCP aberta 22,80` | Essas portas aceitaram a conexão | O host existe e oferece esses serviços |
| `TCP recusada` | O host recusou as conexões | O host existe, mas não oferece nenhuma das 7 portas |
| `ARP` | Sem resposta TCP, mas o host está no cache ARP | O host existe e descarta as conexões (firewall) |
| `... + ARP` | Respondeu e também está no ARP | Evidência dupla, com MAC |

Um endereço que não aparece **não está provado livre**: pode estar desligado, ou atrás de um roteador e com
firewall. O resultado vale **para o ponto da rede de onde você executou**.

### 6.3 MAC, fabricante e marcadores

- O **MAC** só aparece para hosts no mesmo segmento de rede (mesma rede local, sem roteador no meio).
- O **fabricante** vem de uma tabela pequena e conferida. Exemplos: `QEMU/KVM (máquina virtual)`,
  `Raspberry Pi (computador de placa única)`, `TP-Link (fabricante de equipamentos de rede)`. Fora da tabela, aparece
  "fabricante fora da tabela".
- **Endereço aleatório ou virtual** é um MAC administrado localmente: celulares e notebooks com MAC aleatório,
  máquinas virtuais e contêineres.
- **gateway padrão** é o roteador pelo qual este computador sai para outras redes. **este computador** é a máquina
  onde a ferramenta rodou.
- O **nome** (com `--names`) é o que o DNS da rede diz sobre o endereço. Muitos roteadores domésticos não respondem.

### 6.4 Campos do resultado no ATROX

Pelo ATROX, a execução também gera campos estruturados, mostrados no painel **Resultado** e no histórico. Exemplo
real com `127.0.0.0/29` e um servidor de teste em `127.0.0.2:8080` (o gateway da máquina de teste foi omitido):

| Campo | Exemplo real |
| --- | --- |
| Alvo | `127.0.0.0/29` |
| Redes | `127.0.0.0/29` |
| Situação | `concluído` |
| Hosts ativos | `6 de 6` |
| Conexões testadas | `42 de 42` |
| Quantidade de ativos | `6` |
| Este computador | `127.0.0.1` |
| Ativos | `127.0.0.1 (este computador); 127.0.0.2; 127.0.0.3; 127.0.0.4; 127.0.0.5; 127.0.0.6` |

Em uma rede real aparecem também `Gateway padrão`, `Fabricantes ou tipos` (por exemplo
`endereço aleatório ou virtual: 3; QEMU/KVM (máquina virtual): 2`), `Nomes` e `Observações`.

## 7. Códigos de saída

| Código | Significado |
| --- | --- |
| `0` | Mapa feito, mesmo sem host ativo ou parcial porque o tempo acabou |
| `1` | Nenhuma conexão feita com sucesso: falha local de rede |
| `2` | Entrada inválida, alvo fora do escopo, plano que não cabe no tempo ou `--local` indisponível |
| `3` | Interrompido com Ctrl+C ou SIGTERM; o resultado parcial é mostrado |

## 8. Problemas comuns

| Sintoma | Causa provável | O que fazer |
| --- | --- | --- |
| "é um endereço público" ou "não está inteira em rede privada" | Alvo fora das redes privadas | Confira o alvo; não há opção para liberar |
| "endereço especial" | Link local, CGNAT, multicast ou reservado | Use o IP privado do equipamento |
| "mais de 1024 endereços" | Rede maior que /22 | Divida a rede, por exemplo em /23 ou /24 |
| "acima do orçamento" | A taxa é baixa para tantas conexões | Aumente `--rate` ou reduza a rede |
| "--local depende das tabelas do Linux" | Sistema sem `/proc/net` | Informe a rede como alvo |
| "Sem rota padrão e com N redes privadas" | Computador em várias redes, sem saída padrão | Informe uma das redes listadas como alvo |
| Situação "parcial" | Muitos hosts sem resposta | Reduza `--timeout-ms` em rede local ou divida a rede |
| "Quase todos os endereços responderam" | Firewall ou roteador respondendo no lugar dos hosts | Confie mais nos hosts com ARP; teste de outro ponto |
| Nenhum host com MAC | Alvo atrás de um roteador ou sistema sem `/proc` | Normal fora da sua rede local |
| "Falha local ao conectar" | Firewall do seu computador ou limite do sistema | Confira as regras de saída e reduza `--rate` |

## 9. O que a ferramenta não faz

- Não usa ICMP (ping), SYN avulso nem pacotes forjados e não precisa de root. As perguntas ARP que aparecem na
  rede são as do próprio sistema ao abrir as conexões TCP.
- Não testa UDP e não inventaria todas as portas (para isso, use o Port Inventory).
- Não identifica sistema operacional nem versão de serviço.
- Não aceita endereços ou redes públicas, listas de alvos nem nomes de host.
- Não tenta senha, não explora falha e não envia dados aos serviços.

## 10. Limites de segurança embutidos

- só redes privadas e o próprio computador, sem opção para endereço público;
- até /22 em IPv4 (1022 hosts), 256 endereços em IPv6 e 7154 conexões por execução;
- até 500 conexões por segundo e 128 simultâneas, com espera máxima de 2 segundos por conexão;
- 270 segundos por execução (260 com `--names`, mais 10 para os nomes), abaixo dos 300 do perfil `host-safe`;
- planos que não cabem no tempo são recusados antes de qualquer conexão;
- `--plan` e `--local` não enviam pacotes;
- nomes e textos de `/proc` com tamanho limitado e caracteres de controle escapados;
- o arquivo de resultado do ATROX é aberto sem seguir links simbólicos e com permissão `0600`.

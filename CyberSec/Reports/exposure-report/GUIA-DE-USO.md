# Guia de uso do ATROX Exposure Report

Este guia explica para que serve o ATROX Exposure Report, como usar e como ler o resultado. Detalhes de
arquitetura, formato JSON, testes e integração estão no [README.md](README.md).

## 1. Para que serve

Depois de rodar várias ferramentas do ATROX contra um alvo autorizado, você fica com uma pilha de resultados
separados. O Exposure Report junta esses resultados e responde: **o que está exposto, o que merece atenção primeiro e
de onde veio cada informação?**

| Situação | O que o relatório ajuda a decidir |
| --- | --- |
| Fim de um reconhecimento autorizado | Qual é a superfície de exposição do alvo, em um documento só |
| Entrega para o cliente ou para a equipe | Quais pontos revisar primeiro, com evidência e recomendação curta |
| Revisão periódica | O que mudou e quais resultados estão velhos demais para confiar |
| Antes de publicar documentos | O que os metadados revelam, junto com o resto da exposição |

## 2. Antes de começar

**Esta ferramenta não usa a rede.** Ela lê arquivos JSON que você já tem e, se você pedir, grava um Markdown.

| Etapa | Destino | Quando |
| --- | --- | --- |
| Validar as opções e montar o plano | nenhum, sem abrir os JSON | Sempre |
| Ler os JSON | a pasta que você informar | Sem `--plan` |
| Gravar o relatório | a pasta de saída que você escolher | Só com `--output-dir` |

**Achado não é vulnerabilidade.** Cada achado é um indício montado a partir do que a ferramenta de origem registrou.
Confirmar, explorar ou testar qualquer coisa continua dependendo de autorização por escrito do dono do sistema.

**Requisitos.** Python 3.11 ou superior. Não precisa de pacotes.

## 3. Juntar os resultados

Rode as ferramentas com `--format=json` e salve cada saída em uma pasta do caso:

```bash
mkdir -p ~/casos/cliente-x
cd /home/primo/Documentos/sec/workbench/CyberSec
python3 Recon/atrox-recon/main.py example.com --format=json --no-report > ~/casos/cliente-x/recon.json
python3 Recon/tech-fingerprint/main.py example.com --format=json > ~/casos/cliente-x/tecnologias.json
python3 Recon/asn-explorer/main.py AS3333 --format=json > ~/casos/cliente-x/asn.json
python3 Recon/url-collector/main.py --input=urls.txt --domain=example.com --format=json > ~/casos/cliente-x/urls.json
python3 Recon/metadata-extractor/main.py --dir=./publicar --format=json > ~/casos/cliente-x/metadados.json
```

Pelo ATROX, copie a saída JSON da execução para um arquivo `.json` na mesma pasta. Subpastas são lidas até 3 níveis.
Arquivos gerados com `--plan` são reconhecidos e ignorados, com aviso.

## 4. Primeiro passo recomendado: ver o plano

```bash
cd /home/primo/Documentos/sec/workbench/CyberSec/Reports/exposure-report
python3 main.py --input-dir=~/casos/cliente-x --output-dir=~/relatorios --plan
```

O plano mostra quantos `.json` serão lidos, o que foi deixado de fora na listagem (links simbólicos, pastas fundas
demais), para onde vai o relatório e o tráfego (nenhum). Nada é aberto nem criado.

## 5. Gerar o relatório

```bash
python3 main.py --input-dir=~/casos/cliente-x --output-dir=~/relatorios --title="Cliente X, dezembro de 2026"
```

O terminal mostra o resumo, as fontes (`F1`, `F2`...), os arquivos ignorados e até 20 achados. O Markdown fica em
`~/relatorios/relatorio-exposicao-<data>.md`, com permissão `0600`. Rodar de novo cria outro arquivo
(`...-2.md`), nunca sobrescreve.

Opções úteis:

| Quero... | Opção |
| --- | --- |
| Ver só o que é médio ou pior | `--min-severity=medium` |
| Considerar antigo o que tem mais de uma semana | `--max-age-days=7` |
| Ler mais arquivos | `--max-files=500` |
| Integrar com outro programa | `--format=json` |

## 6. Como ler o resultado

### Fontes e datas

Cada arquivo lido vira uma fonte `F1`, `F2`... A tabela "Escopo e fontes" mostra o arquivo, a ferramenta, a versão, o
alvo, a situação registrada pela ferramenta e a data da coleta. Uma fonte mais velha que o limite aparece como
**(antigo)** em todo lugar em que é citada. Um resultado antigo pode não refletir mais o estado do alvo.

### Inventário de ativos

Tabelas por tipo: domínios e hosts, IPs, portas e serviços, tecnologias, ASN, prefixos, URLs de interesse e documentos.
O mesmo ativo visto por várias ferramentas aparece uma vez, com todas as fontes.

### Achados

| Severidade | Leitura sugerida |
| --- | --- |
| Alta | Revise primeiro: a ferramenta de origem classificou como alto (por exemplo, GPS em foto, certificado expirado) |
| Média | Revise no mesmo ciclo: serviço com ponto de atenção, `.git` ou backup listado, nomes em documentos |
| Baixa | Planeje: versão exposta, mapa de código-fonte, parâmetro sensível na URL |
| Informativa | Contexto para o inventário: porta aberta sem ponto de atenção, API, login |

Cada achado diz se a severidade foi **declarada pela ferramenta de origem** ou veio do **mapeamento conservador do
relatório** (tabela completa no README). URLs de interesse nunca foram acessadas: a existência não foi verificada.

### Texto estranho no relatório

Para que nada vindo dos JSON vire link, imagem ou HTML, o Markdown mostra `https[:]//example[.]com` no lugar de
endereços, `contato[@]example[.]com` no lugar de e-mails e `foto[.]jpg` no lugar de nomes com ponto. O valor original
está na saída JSON. Valores que as ferramentas mascararam (`***`, `[REDACTED]`) continuam mascarados.

## 7. Pelo ATROX

```bash
atrox run <id> --param input_dir=/caminho/casos/cliente-x --param plan=true
atrox run <id> --param input_dir=/caminho/casos/cliente-x --param output_dir=/caminho/relatorios
```

A tela de resultado mostra a situação, as fontes, os ativos, os achados por severidade, os principais achados e o
caminho do relatório gravado.

## 8. Problemas comuns

| Mensagem ou sintoma | Causa e solução |
| --- | --- |
| `nenhuma fonte reconhecida` (código 1) | A pasta não tem JSON das sete ferramentas suportadas, ou só tem JSON de plano. Rode as ferramentas sem `--plan` e com `--format=json` |
| `JSON só de plano` | O arquivo foi gerado com `--plan`. Rode a ferramenta sem essa opção |
| `versão de esquema não suportada` | A ferramenta mudou o formato (`schema_version` diferente de 1). Atualize o Exposure Report |
| `JSON inválido` | A saída tem texto antes ou depois do JSON (por exemplo, usou `--format=text`) |
| `link simbólico, não seguido` | Copie o arquivo para a pasta em vez de criar um link |
| `A pasta da ferramenta não recebe relatórios gerados` | Escolha uma pasta de saída fora de `CyberSec/` para não versionar o relatório |
| Situação `parcial` | Algum limite foi atingido (arquivos, tamanho, tempo, achados) ou o Markdown não pôde ser gravado; veja "Observações" |

## 9. Cuidados

- O relatório reúne nomes de pessoas, caminhos internos, localização e endereços: trate-o como dado sensível do
  cliente, guarde fora do repositório e compartilhe só com quem participa do trabalho autorizado.
- Confira as datas antes de tirar conclusões: o relatório é tão atual quanto a fonte mais antiga que ele cita.

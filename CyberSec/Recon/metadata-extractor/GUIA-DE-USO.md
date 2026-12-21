# Guia de uso do ATROX Metadata Extractor

Este guia explica para que serve o ATROX Metadata Extractor, o que ele faz, como usar e como ler o resultado.
Detalhes de arquitetura, testes e integração estão no [README.md](README.md).

## 1. Para que serve

Fotos e documentos carregam informação que não aparece na tela: o nome de quem escreveu, a empresa, o programa usado,
o lugar onde a foto foi tirada, o número de série da câmera, a pasta do computador onde o arquivo foi salvo e até
comentários e trechos apagados. O Metadata Extractor responde: **o que este arquivo revela sobre quem o produziu?**

| Situação | O que o resultado ajuda a decidir |
| --- | --- |
| Antes de publicar fotos no site ou nas redes | Se alguma foto entrega o endereço de casa pelo GPS |
| Antes de enviar uma proposta ou um relatório | Se ficaram comentários internos, revisões ou nomes que não deveriam sair |
| Revisão da pasta pública de um projeto | Quais arquivos expõem usuários, servidores e caminhos internos |
| Investigação OSINT autorizada | O que documentos públicos de um alvo revelam sobre pessoas, software e rede |

## 2. Antes de começar

**A ferramenta só lê.** Ela não usa a rede, não altera nenhum arquivo e não segue links simbólicos. Também não remove
metadados: nesta versão ela só mostra o que existe.

**Use em arquivos seus ou com autorização.** Em OSINT, analise apenas documentos que você obteve de forma legítima e
dentro do escopo combinado. O resultado reúne dados pessoais de terceiros: guarde e compartilhe com cuidado.

**Requisitos.** Python 3.11 ou superior. Não precisa de `exiftool` nem de pacotes.

## 3. Primeiro passo recomendado: ver o plano

O plano lista os arquivos que seriam lidos, **sem abrir o conteúdo de nenhum**:

```bash
python3 main.py --dir=exemplo --plan
```

Saída real de 21/12/2026 (o caminho do alvo foi encurtado):

```text
ATROX Metadata Extractor 0.1.0
Plano
-----
  Alvo                    exemplo (pasta)
  Tráfego de rede         nenhum, somente leitura de arquivos locais
  Arquivos encontrados    3, 4.889 bytes (4.8 KiB) a ler
  Limites                 até 100 arquivo(s), profundidade 5, 64 MiB por arquivo
  Nenhum arquivo é alterado. Links simbólicos nunca são seguidos.

Arquivos
--------
  foto.jpg  987 bytes  pela extensão: imagem JPEG  será lido
  proposta.docx  2.560 bytes (2.5 KiB)  pela extensão: documento Word (OOXML)  será lido
  relatorio.pdf  1.342 bytes (1.3 KiB)  pela extensão: documento PDF  será lido
```

Confira principalmente **Alvo**, **Arquivos encontrados** e **Limites**. Pastas grandes podem precisar de
`--max-files` maior ou de várias execuções por subpasta.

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

`<id>` é o número que o `atrox tools list` mostra para o ATROX Metadata Extractor. A aprovação associa o perfil
`host-safe` e fixa o hash do `main.py`. Se o arquivo mudar, o ATROX exige nova revisão.

Execuções (os caminhos precisam ser absolutos):

```bash
atrox run <id> --param directory=/home/usuario/publicar --param plan=true
atrox run <id> --param directory=/home/usuario/publicar
atrox run <id> --param file=/home/usuario/publicar/foto.jpg
atrox run <id> --param directory=/home/usuario/publicar --param max_depth=0
atrox run <id> --param file=/home/usuario/publicar/relatorio.pdf --param output_format=json
```

O ATROX confere se o arquivo ou a pasta existe, mostra os argumentos montados e pede confirmação antes de executar.
Ao final, além da saída, ele mostra o painel **Resultado** com os campos estruturados (seção 6.4).

### 4.2 Pela interface gráfica do ATROX

1. Em Ferramentas, selecione **ATROX Metadata Extractor** (categoria Recon).
2. Na primeira vez, use **Revisar e aprovar** e confirme o perfil `host-safe`.
3. Ao executar, a revisão de execução mostra um formulário montado a partir do manifesto:

| Campo no formulário | Parâmetro | Observação |
| --- | --- | --- |
| Arquivo para analisar | `file` | Preencha este **ou** a pasta |
| Pasta para analisar (com subpastas) | `directory` | Preencha esta **ou** o arquivo |
| Somente listar o que seria lido (sem abrir conteúdo) | `plan` | Recomendado na primeira execução em uma pasta |
| Máximo de arquivos | `max_files` | 1 a 500, padrão 100 |
| Níveis de subpasta | `max_depth` | 0 a 20, padrão 5 |
| Tamanho máximo lido por arquivo (MiB) | `max_size_mib` | 1 a 256, padrão 64 |
| Formato da saída | `output_format` | `text` (padrão) ou `json` |

4. Revise os argumentos exibidos e confirme. A saída e os campos do resultado ficam no histórico de execuções.

## 5. Como usar direto, sem o ATROX

```bash
cd /home/primo/Documentos/sec/workbench/CyberSec/Recon/metadata-extractor
python3 main.py --help
python3 main.py CAMINHO [opções]
```

### Receitas

| Objetivo | Comando |
| --- | --- |
| Ver o que seria lido numa pasta, sem abrir nada | `python3 main.py --dir=./publicar --plan` |
| Revisar uma foto antes de postar | `python3 main.py foto.jpg` |
| Revisar a pasta que vai para o site | `python3 main.py ./publicar` |
| Só a própria pasta, sem subpastas | `python3 main.py ./publicar --max-depth=0` |
| Pasta grande com arquivos pesados | `python3 main.py ./acervo --max-files=500 --max-size-mib=16` |
| Guardar para comparar ou para outra ferramenta | `python3 main.py ./publicar --format=json > metadados.json` |
| Conferir um documento de OSINT autorizado | `python3 main.py --file=documento-publico.pdf` |

## 6. Como ler o resultado

### 6.1 Seções da saída em texto

| Seção | O que mostra |
| --- | --- |
| Resumo | Situação, quantos arquivos foram lidos, quantos têm metadados e pontos de atenção, tipos encontrados |
| Arquivo | Uma seção por arquivo: identidade (tipo, tamanho, SHA-256), metadados por grupo, pontos de atenção e observações |
| Arquivos sem detalhes | Só aparece em pastas enormes, quando a saída chegaria perto de 1 MiB; os arquivos restantes vêm em uma linha |
| Itens ignorados | Links simbólicos, arquivos especiais, pastas além da profundidade e itens além dos limites |
| Observações | Limites atingidos, interrupção, arquivos que não puderam ser lidos |

Cada valor vem com a origem entre colchetes, como `[EXIF]`, `[XMP]`, `[PDF Info]` ou `[docProps/core.xml]`. O mesmo dado
em duas origens aparece duas vezes, porque cada cópia precisa ser removida separadamente.

### 6.2 Situação de cada arquivo

| Situação | O que aconteceu |
| --- | --- |
| metadados analisados | O formato é suportado e foi lido inteiro |
| formato sem extração nesta versão | Tipo, tamanho e SHA-256 apenas (texto, áudio, vídeo, executáveis) |
| acima do limite de leitura | Maior que `--max-size-mib`: só tipo pelo início do arquivo e tamanho |
| não foi possível ler | Sem permissão ou o arquivo sumiu; o motivo aparece nas observações |

### 6.3 Pontos de atenção

| Nível | Ponto | Por que importa |
| --- | --- | --- |
| alta | Coordenadas GPS | Mostram onde a foto foi tirada, muitas vezes a casa de alguém |
| alta | Número de série | Liga fotos e documentos ao mesmo equipamento, mesmo publicados em lugares diferentes |
| alta | Nome de usuário do sistema | Sai de caminhos como `C:\Users\joao.silva`; ajuda a deduzir logins |
| alta | Revisões e versões anteriores | Texto apagado, revisões não aceitas e versões antigas de um PDF continuam no arquivo |
| alta | Conteúdo oculto | Planilhas ocultas, slides ocultos e anotações do apresentador |
| média | Comentários | Observações internas que não aparecem na impressão |
| média | Nomes de pessoas e organizações | Autor, revisor, empresa e gerente; material para engenharia social |
| média | Máquinas e servidores | Nomes como `\\SRV-ARQUIVOS` ou o computador do EXIF mapeiam a rede interna |
| média | Caminhos internos | Estrutura de pastas, modelos e vínculos com outros arquivos |
| média | Local declarado | Cidade, estado e país preenchidos no arquivo |
| média | Arquivos anexados | Anexos dentro de um PDF, com metadados próprios |
| baixa | Programas e versões | Software desatualizado ajuda quem procura falhas conhecidas |
| baixa | Marca e modelo do equipamento | Liga arquivos da mesma origem |

Um ponto de atenção é um lembrete do que conferir antes de publicar, não uma prova de vazamento. Um nome de autor, por
exemplo, pode ser exatamente o que você quer mostrar.

### 6.4 Campos do resultado no ATROX

Pelo ATROX, a execução também gera campos estruturados, mostrados no painel **Resultado** e no histórico. Exemplo
real de 21/12/2026 com uma pasta de arquivos de teste (foto, documentos do Office e do LibreOffice e PDF; o caminho
do alvo foi encurtado e a lista de comentários foi cortada aqui por espaço):

| Campo | Exemplo real |
| --- | --- |
| Alvo | `amostras (pasta)` |
| Situação | `concluído` |
| Arquivos lidos | `11 de 11` |
| Com metadados | `10` |
| Com pontos de atenção | `10` |
| Pontos de atenção | `14 alta, 24 média, 9 baixa` |
| Coordenadas GPS | `disfarcado.pdf: -25.430000, -49.270000; foto.jpg: -25.430000, -49.270000` |
| Usuários e máquinas | `lucia; joao.silva; fulano; ESTACAO-07` |
| Números de série | `0123456789; SN-445566` |
| Caminhos internos | `/home/lucia/Modelos/oficio.ott; file:///C:\Users\joao.silva\AppData\Roaming\Microsoft\Templates\Proposta.dotm; C:\Users\fulano\Desktop\relatorio final.docx` |
| Comentários, revisões e conteúdo oculto | `proposta.docx: Trecho apagado que continua no arquivo: valor real: R$ 90 mil; planilha.xlsx: Planilha oculta: Salários; ...` |
| Extensão diferente do conteúdo | `disfarcado.pdf (imagem JPEG)` |
| Observações | `1 item(ns) ignorado(s): link simbólico, nunca seguido` |

## 7. Códigos de saída

| Código | Significado |
| --- | --- |
| `0` | Análise feita, mesmo sem metadados ou parcial porque um limite de tempo ou de leitura foi atingido |
| `1` | Nenhum arquivo pôde ser lido: pasta vazia, sem permissão ou tudo acima do limite |
| `2` | Entrada inválida: alvo ausente, repetido, inexistente, link simbólico ou do tipo errado |
| `3` | Interrompido com Ctrl+C ou SIGTERM; o resultado parcial é mostrado |

## 8. Problemas comuns

| Sintoma | Causa provável | O que fazer |
| --- | --- | --- |
| "Informe o alvo" | Nenhum arquivo nem pasta informado | Preencha `file` ou `directory` (ou passe o caminho) |
| "Informe um único alvo" | Arquivo e pasta preenchidos juntos | Deixe só um |
| "é um link simbólico" | O caminho aponta para outro lugar | Informe o caminho real do arquivo ou da pasta |
| "Era esperado um(a) arquivo" | `--file` apontando para pasta, ou o contrário | Use `--dir` para pastas e `--file` para arquivos |
| Muitos "além do limite de arquivos" | A pasta tem mais arquivos que `--max-files` | Aumente o limite ou rode por subpasta |
| "acima do limite de leitura" | Arquivo maior que `--max-size-mib` | Aumente o limite só para esse arquivo |
| Situação "parcial" | Tempo de 270 s ou 1 GiB lido atingido | Divida a pasta |
| "XML com DOCTYPE ou ENTITY recusado" | Documento montado de forma incomum, possivelmente hostil | A parte foi ignorada de propósito; o restante foi lido |
| "PDF cifrado" | O PDF tem senha ou permissões | Os metadados cifrados não são lidos nesta versão |
| Nada encontrado numa foto de celular | Muitos apps e redes sociais já removem os metadados | Confira o arquivo original, não a cópia baixada |

## 9. O que a ferramenta não faz

- Não remove nem altera metadados.
- Não acessa a rede, não consulta serviços de geolocalização e não abre links encontrados nos arquivos.
- Não decifra PDFs nem documentos protegidos por senha.
- Não extrai metadados de áudio, vídeo, HEIC e GIF, nem decodifica IPTC e MakerNotes.
- Não segue links simbólicos e não lê dispositivos, FIFOs ou sockets.

## 10. Limites de segurança embutidos

- somente leitura, sem rede, sem seguir links simbólicos, conferindo que cada arquivo aberto é um arquivo comum;
- até 500 arquivos, 20 níveis de subpasta, 20 mil itens percorridos, 256 MiB por arquivo, 1 GiB no total e 270 s;
- XML com `DOCTYPE` ou `ENTITY` recusado antes da leitura, com limite de tamanho, elementos e profundidade;
- ZIP com no máximo 10 mil membros, sem membros cifrados, razão de compressão de até 200:1 e 64 MiB descomprimidos;
- PDF com até 64 MiB analisados e 64 MiB descomprimidos;
- caracteres de controle e invisíveis escapados em toda saída;
- o arquivo de resultado do ATROX é aberto sem seguir links simbólicos e com permissão `0600`.

# ATROX Metadata Extractor

Ferramenta 14 da lista OSINT do ATROX CyberSec Workbench. Mostra o que um arquivo revela nos metadados: quem o
criou, em que empresa, com qual programa, quando, onde (GPS), com qual equipamento, em quais pastas e máquinas, e o que
ficou escondido dentro dele (comentários, revisões, planilhas e slides ocultos). Serve para revisar arquivos **antes
de publicar** e para entender o que um documento público revela numa investigação OSINT autorizada.

| Campo | Valor |
| --- | --- |
| Identificador | `recon.metadata_extractor` |
| Versão | 0.1.1 (alfa) |
| Categoria | `recon` (risco base médio) |
| Linguagem | Python 3.11 ou superior, somente biblioteca padrão |
| Ponto de entrada | `main.py` |
| Perfil sugerido | `host-safe` (sugestão; a aprovação é sempre humana) |
| Resultado estruturado | `[output] format = "json"` (campos na tela de resultado do ATROX) |

## Objetivos

- Responder "o que este arquivo, ou esta pasta, entrega sobre mim ou sobre a empresa?" antes da publicação.
- Apontar, com explicação curta, o que merece atenção: GPS, nomes, caminhos com nome de usuário, números de série,
  comentários e revisões ocultos.
- Ler somente: nenhum arquivo é alterado, nenhum link simbólico é seguido e nenhum byte vai para a rede.
- Resistir a arquivos hostis (XML com entidades, ZIP bomba, PDF malformado) sem travar nem estourar memória.

## Funcionalidades

| Formato | Onde a ferramenta procura |
| --- | --- |
| JPEG | EXIF (inclusive GPS e número de série), XMP, comentário `COM` |
| PNG | `tEXt`, `zTXt`, `iTXt` (inclusive XMP), `eXIf`, perfil EXIF em texto, `tIME` |
| TIFF | Diretórios EXIF e GPS e o XMP embutido |
| WebP | Blocos `EXIF` e `XMP` |
| PDF | Dicionário Info (inclusive dentro de object streams comprimidos e as versões anteriores deixadas por atualizações incrementais), XMP dos fluxos de metadados, anexos, cifragem |
| docx, xlsx, pptx | `docProps/core.xml`, `app.xml`, `custom.xml`; comentários e autores; revisões controladas e trechos apagados; planilhas ocultas; slides ocultos e anotações do apresentador; modelos e vínculos externos nos `.rels` |
| odt, ods, odp, odg | `meta.xml` (autores, gerador, datas, modelo, propriedades), comentários e alterações registradas em `content.xml` |

O tipo é detectado pelo **conteúdo** (assinatura), não pela extensão. Quando os dois divergem, a ferramenta avisa.
Outros formatos (texto, áudio, vídeo, GIF, executáveis) aparecem com tipo, tamanho e SHA-256, sem extração.

Para cada arquivo lido:

| Grupo | Exemplos |
| --- | --- |
| Identidade | tipo detectado, tamanho, SHA-256 |
| Pessoas e organizações | autor, último a modificar, empresa, gerente, autores de comentários e revisões |
| Software e versões | aplicativo e versão, produtor do PDF, firmware |
| Datas | criação, modificação, captura, impressão |
| Localização | coordenadas GPS em graus decimais, altitude, cidade e país declarados |
| Dispositivo | marca, modelo, número de série do corpo e da lente |
| Caminhos internos | modelos anexados, caminhos citados no título, vínculos externos |
| Usuários e máquinas | nomes de usuário e de servidor deduzidos dos caminhos, computador do EXIF |
| Comentários, revisões e conteúdo oculto | quantidade, autores e trechos |

### Pontos de atenção

| Nível | Ponto |
| --- | --- |
| alta | Coordenadas GPS, número de série, nome de usuário do sistema, revisões e versões anteriores, conteúdo oculto |
| média | Comentários, nomes de pessoas e organizações, máquinas e servidores, caminhos internos, local declarado, anexos |
| baixa | Programas e versões, marca e modelo do equipamento |

## Estrutura interna

```text
metadata-extractor/
├── atrox-tool.toml              manifesto lido pelo ATROX (7 parâmetros tipados, [output])
├── main.py                      ponto de entrada
├── metadata_extractor/
│   ├── domain/                  tipos de arquivo, campos, identidades, privacidade, relatório, texto seguro
│   ├── application/             opções e limites, plano, análise de um arquivo e ExtractionService
│   ├── infrastructure/          sistema de arquivos sem seguir links, relógio
│   │   └── formats/             EXIF, XMP, JPEG, PNG, TIFF, WebP, PDF, OOXML, ODF, ZIP e XML seguros
│   ├── reports/                 saída em texto, JSON e campos de resultado do ATROX
│   ├── cli/                     argumentos e fluxo da linha de comando
│   ├── composition.py           montagem das dependências
│   └── api.py                   API pública para uso em Python
└── tests/                       117 testes, arquivos de exemplo gerados em memória
```

As camadas seguem a regra de dependência da Clean Architecture: `domain` não importa nada do projeto,
`application` depende só do domínio e de portas (`typing.Protocol`), e a infraestrutura implementa essas portas.

## Dependências

Nenhuma dependência de execução, só a biblioteca padrão (`struct`, `zlib`, `zipfile`, `xml.parsers.expat`,
`hashlib`). O ATROX executa ferramentas com o `python3` do sistema e não instala pacotes, por isso o
`requirements.txt` está vazio. Não usa `exiftool`.

Para desenvolvimento: `pytest`, `ruff` e `mypy`, os mesmos do ambiente do workbench (`.venv`).

## Instalação

Não há instalação. Basta Python 3.11 ou superior:

```bash
python3 --version
python3 main.py --help
```

## Execução

```bash
python3 main.py CAMINHO [opções]
python3 main.py --file=ARQUIVO [opções]
python3 main.py --dir=PASTA [opções]
```

Informe um único alvo. `CAMINHO` aceita arquivo ou pasta; `--file` e `--dir` exigem o tipo certo. Um alvo que seja
link simbólico é recusado.

| Opção | Efeito |
| --- | --- |
| `--plan` | Lista o que seria lido (nome, tamanho, tipo pela extensão) e sai, **sem abrir nenhum conteúdo** |
| `--max-files N` | Máximo de arquivos, 1 a 500 (padrão 100) |
| `--max-depth N` | Níveis de subpasta, 0 a 20 (padrão 5); 0 lê só a própria pasta |
| `--max-size-mib MIB` | Tamanho máximo lido por arquivo, 1 a 256 (padrão 64); acima disso, só tipo e tamanho |
| `--format text\|json` | Saída padrão legível (padrão) ou JSON puro |
| `--version` | Mostra a versão e sai |

Códigos de saída: `0` análise feita, completa ou parcial por limite; `1` nenhum arquivo pôde ser lido (pasta vazia,
sem permissão, tudo acima do limite); `2` entrada inválida; `3` interrompido (Ctrl+C ou SIGTERM), com o resultado
parcial. Não encontrar metadado é um resultado válido e termina com `0`.

## Exemplos de uso

```bash
python3 main.py foto.jpg
python3 main.py --dir=./publicar --plan
python3 main.py ./publicar
python3 main.py --file=relatorio.pdf --format=json > relatorio-metadados.json
python3 main.py ~/Documentos --max-files=300 --max-depth=2 --max-size-mib=16
```

## Exemplo de saída

Execução real de `python3 main.py --file=exemplo/foto.jpg` em 21/12/2026, com uma foto de teste gerada pelos
próprios testes (o caminho do alvo foi encurtado):

```text
ATROX Metadata Extractor 0.1.1
Resumo
------
  Alvo                    exemplo/foto.jpg (arquivo)
  Situação                concluído
  Arquivos lidos          1 de 1
  Com metadados           1
  Com pontos de atenção   1
  Pontos de atenção       2 alta, 3 média, 2 baixa
  Tipos                   imagem JPEG: 1
  Tráfego de rede         nenhum, somente leitura de arquivos locais
  Duração                 menos de 1 s

Arquivo foto.jpg
----------------
  Tipo                    imagem JPEG
  Tamanho                 987 bytes
  SHA-256                 f556da787b723c5307459cb85ca08e7f9c398cd29561f36946e04f340c6da0c6
  Situação                metadados analisados

  Pessoas e organizações
    Autor: Maria Fotógrafa [XMP]

  Software e versões
    Software: Firmware 1.0.2 [EXIF]
    Programa de criação: Editor de Fotos 3.2 [XMP]

  Datas
    Capturado em: 2026-12-01 10:20:30 [EXIF]

  Localização
    Coordenadas (latitude, longitude): -25.430000, -49.270000 [EXIF GPS]
    Altitude (m): 760 [EXIF GPS]
    Cidade: Curitiba [XMP]

  Dispositivo
    Marca: Canon [EXIF]
    Modelo: EOS 90D [EXIF]
    Número de série do corpo: 0123456789 [EXIF]
    Número de série do corpo: SN-445566 [XMP]

  Comentários, revisões e conteúdo oculto
    Comentário JPEG: foto da casa nova [JPEG COM]

  Pontos de atenção
    [alta] Coordenadas GPS: -25.430000, -49.270000
      Mostram onde o arquivo foi criado; numa foto tirada em casa ou no trabalho, revelam o endereço.
    [alta] Número de série: 0123456789; SN-445566
      Liga o arquivo a um equipamento específico e a outras fotos ou documentos feitos com ele.
    [média] Comentários: foto da casa nova
      Comentários costumam guardar observações internas e não aparecem na impressão nem na leitura rápida.
    [média] Nomes de pessoas e organizações: Maria Fotógrafa
      Identificam autores, revisores, empresa e gerente; servem para engenharia social e para montar e-mails.
    [média] Local declarado: Curitiba
      Cidade, estado ou país indicam onde o arquivo foi produzido.
    [baixa] Programas e versões: Firmware 1.0.2; Editor de Fotos 3.2
      Ajudam a escolher falhas conhecidas contra quem produziu o arquivo.
    [baixa] Marca e modelo do equipamento: Canon; EOS 90D
      Indicam o equipamento usado e ajudam a ligar arquivos da mesma origem.
```

## Saída JSON

`--format=json` escreve um único objeto no stdout, com `schema_version` 1. É o formato previsto para outras
ferramentas lerem (por exemplo, um futuro relatório de exposição).

| Chave | Conteúdo |
| --- | --- |
| `schema_version` | `1` |
| `tool` | `id`, `name` e `version` |
| `target` | `path` (escapado) e `kind` (`file` ou `directory`) |
| `status` | `ok`, `partial` (limite de tempo ou de leitura atingido), `interrupted` ou `failed` |
| `started_at`, `finished_at`, `duration_seconds` | Datas em UTC (ISO 8601) e duração |
| `traffic` | Sempre `none` |
| `limits` | `max_files`, `max_depth`, `max_size_bytes`, `max_total_bytes`, `max_entries`, `budget_seconds` |
| `summary` | `files_planned`, `files_processed`, `files_read`, `files_with_metadata`, `files_with_findings`, `findings` (`high`, `medium`, `low`) e `types` (contagem por tipo) |
| `files` | Um objeto por arquivo processado (tabela abaixo) |
| `skipped` | `total`, `by_reason` (`symlink`, `special`, `depth`, `file_limit`, `entry_limit`, `unreadable_directory`) e `examples` (até 50, com `path` e `reason`) |
| `observations` | Avisos gerais em texto |

Cada item de `files`:

| Chave | Conteúdo |
| --- | --- |
| `path` | Caminho relativo ao alvo, escapado |
| `size`, `sha256` | Tamanho em bytes e SHA-256 (`null` quando o arquivo não foi lido) |
| `type`, `type_label` | Tipo pelo conteúdo (`jpeg`, `png`, `tiff`, `webp`, `pdf`, `docx`, `xlsx`, `pptx`, `odt`, `ods`, `odp`, `odg`, `zip`, `mp4`, `unknown` e outros) e o nome legível |
| `extension`, `extension_mismatch` | Extensão em minúsculas e, quando ela indica outro tipo, o tipo esperado por ela |
| `status` | `analyzed`, `unsupported`, `empty`, `too_large` ou `unreadable` |
| `gps` | Lista com `latitude`, `longitude`, `altitude` e `source` |
| `fields` | Lista com `category`, `kind`, `label`, `value` e `source` |
| `findings` | Lista com `kind`, `severity` (`high`, `medium`, `low`), `title`, `explanation` e `evidence` |
| `notes` | Observações do arquivo (divergência de extensão, partes ignoradas, cifragem) |
| `details_omitted` | `true` quando o limite de saída obrigou a mostrar só a identidade; nesse caso vêm `field_count` e `finding_count` no lugar das listas |

Valores de `category`: `people`, `software`, `dates`, `location`, `device`, `paths`, `accounts`, `comments`,
`document`, `other`. Valores de `kind`: `person`, `organization`, `software`, `date`, `gps`, `altitude`, `place`,
`device`, `serial`, `path`, `user`, `machine`, `comment`, `revision`, `hidden`, `embedded`, `description`,
`identifier`, `other`. Valores de `findings.kind`: `gps`, `serial_number`, `user_name`, `revisions`,
`hidden_content`, `comments`, `names`, `machines`, `internal_paths`, `place`, `embedded_files`, `software`, `device`.

Com `--plan`, o objeto tem `schema_version`, `tool`, `target` e `plan` (`traffic`, `limits`, `files_total`,
`bytes_to_read`, `files` com `path`, `size`, `extension`, `expected_type` e `action`, `skipped` e `observations`).

## Testes

```bash
cd CyberSec/Recon/metadata-extractor
../../../.venv/bin/pytest
../../../.venv/bin/ruff check .
../../../.venv/bin/ruff format --check .
../../../.venv/bin/mypy
```

Uma fixture automática bloqueia toda a rede. Os arquivos de exemplo (JPEG com GPS, PNG, TIFF, WebP, PDF com object
stream, XMP comprimido e atualização incremental, docx, xlsx, pptx e odt) são montados em memória por
`tests/builders.py` e gravados só em pastas temporárias do pytest; nenhum binário fica no repositório. Há testes de
XML com DOCTYPE e ENTITY, ZIP bomba, membros demais, membro cifrado, PNG e PDF com descompressão gigante, arquivos
truncados e corrompidos byte a byte, links simbólicos, FIFO, caracteres de controle, limites de pasta, tempo,
interrupção por SIGTERM e tamanho máximo da saída. `test_manifest.py` valida o manifesto com o leitor real do ATROX e
confere se a versão do código, a do manifesto e a do CHANGELOG são iguais.

## Versionamento

A ferramenta segue o Versionamento Semântico, independente da versão do ATROX. As mudanças ficam no
[CHANGELOG.md](CHANGELOG.md) e as tags têm o formato `metadata-extractor/vX.Y.Z`.

| Mudança | Versão |
| --- | --- |
| Correção ou campo novo extraído, sem mudar parâmetros nem o formato do JSON | patch (`0.1.1`) |
| Formato novo, ponto de atenção novo ou parâmetro novo, compatível com o uso anterior | minor (`0.2.0`) |
| Parâmetro renomeado ou removido, ou mudança incompatível no JSON (`schema_version`) | major (a partir de `1.0.0`) |

Para lançar uma versão, altere a versão em `metadata_extractor/__init__.py` e em `atrox-tool.toml`, mova as entradas
de "Não lançado" para a nova seção do CHANGELOG e crie a tag. O processo completo está em
[docs/releases.md](../../../docs/releases.md). Mudar o código do pacote não altera o hash do `main.py`, então não
exige nova aprovação no ATROX. Mudar o `main.py` exige.

## Integração com o ATROX

### Catálogo e execução

```bash
atrox dirs add /home/primo/Documentos/sec/workbench/CyberSec
atrox scan
atrox tools show <id>
atrox tools approve <id>
atrox run <id> --param directory=/home/usuario/publicar --param plan=true
atrox run <id> --param directory=/home/usuario/publicar
atrox run <id> --param file=/home/usuario/publicar/relatorio.pdf
```

O `<id>` é o número do catálogo exibido por `atrox tools list`. O manifesto declara 7 parâmetros tipados (`file`,
`directory`, `plan`, `max_files`, `max_depth`, `max_size_mib`, `output_format`). O alvo usa os tipos `file` e
`directory` do ATROX, que exigem caminho absoluto e conferem a existência no plano; por isso há dois parâmetros
opcionais em vez de um obrigatório. Informe só um deles: sem nenhum, ou com os dois, a ferramenta termina com código
`2` e explica o motivo.

Ao final da execução, o ATROX mostra os campos do resultado estruturado:

| Campo | Quando aparece |
| --- | --- |
| `Alvo`, `Situação`, `Arquivos lidos`, `Com metadados`, `Com pontos de atenção`, `Pontos de atenção` | Sempre |
| `Coordenadas GPS` | Quando algum arquivo tem GPS |
| `Pessoas e organizações`, `Usuários e máquinas`, `Números de série`, `Caminhos internos`, `Locais declarados`, `Dispositivos`, `Software` | Quando houver valores (sem repetição, de todos os arquivos) |
| `Comentários, revisões e conteúdo oculto` | Quando algum arquivo tiver |
| `Extensão diferente do conteúdo` | Quando a extensão indicar outro tipo |
| `Tipos`, `Observações` | Quando houver |

Cada campo tem no máximo 2000 caracteres; a lista completa está na saída da execução. O arquivo de resultado só é
escrito quando o ATROX define `ATROX_RESULT_FILE`. Ele é aberto com `O_NOFOLLOW` e permissão `0600`. Uma falha ao
escrevê-lo vira aviso no stderr e não altera o código de saída. Com `plan`, nenhum campo é gravado.

### API Python

```python
from metadata_extractor.api import ExtractionOptions, Severity, create_extraction_service

service = create_extraction_service()
options = ExtractionOptions(max_files=50, max_depth=2)
plan = service.plan("/home/usuario/publicar", options)
result = service.run(plan)

[
    (item.display, finding.title)
    for item in result.files
    for finding in item.findings
    if finding.severity is Severity.HIGH
]
```

- `extract` e `run` devolvem `ExtractionResult` (dataclasses imutáveis), nunca texto. Alvo inexistente, link
  simbólico ou do tipo errado levanta `InvalidTargetError`.
- `plan` só lista nomes e tamanhos, sem abrir conteúdo, e serve para a tela de confirmação.
- Sistema de arquivos, leitor de formatos e relógio são portas (`typing.Protocol`), então a GUI e os testes podem
  injetar outros.

## Limitações conhecidas

- **Não remove metadados.** Por enquanto só mostra; limpar fica para uma versão futura.
- Áudio e vídeo (MP3, MP4, MOV, WAV, Ogg, FLAC, Matroska), HEIC/AVIF e GIF aparecem só com tipo, tamanho e SHA-256.
- No JPEG, o bloco Photoshop/IPTC e o XMP estendido são apontados, mas não decodificados. MakerNotes dos
  fabricantes (onde algumas câmeras guardam o número de série) não são lidas.
- PDF cifrado: só a presença da cifragem é informada; nada é decifrado. Fluxos com filtros diferentes de
  `FlateDecode` não são lidos. Em PDF maior que 64 MiB, só os primeiros e os últimos 32 MiB são analisados.
- XML em UTF-16 ou UTF-32 é recusado (os formatos suportados usam UTF-8 na prática).
- Nomes de usuário são deduzidos de caminhos conhecidos (`C:\Users`, `/home`, `/Users`); outros formatos de caminho
  aparecem só como caminho.
- Revisões controladas do Word são procuradas no corpo (`word/document.xml`), não em cabeçalhos e rodapés.
- O resultado vale para o arquivo como está no disco; metadados que o site ou o aplicativo de destino removem ou
  acrescentam na publicação não são previstos.

## Considerações de segurança

- **Somente leitura local.** Nenhum tráfego de rede, nenhum arquivo alterado ou criado (exceto o resultado do ATROX
  em `ATROX_RESULT_FILE`). A leitura tenta não atualizar o horário de acesso (`O_NOATIME`) quando o sistema permite.
- Links simbólicos nunca são seguidos: são pulados na pasta, recusados como alvo e a abertura usa `O_NOFOLLOW`
  e confere que é um arquivo comum, o que cobre a troca por um link depois do plano. FIFO, dispositivos e sockets
  são pulados sem bloquear.
- XML com `DOCTYPE` ou `ENTITY` é recusado antes da leitura, e o parser também recusa declarações; há limites de
  tamanho (8 MiB), de elementos e de profundidade.
- ZIP: até 10 mil membros, membros cifrados recusados, tamanho declarado e lido limitado, razão de compressão acima
  de 200:1 recusada e até 64 MiB descomprimidos por arquivo.
- PDF: até 64 MiB analisados, 256 object streams, 8 MiB por fluxo descomprimido e 64 MiB no total; objetos
  aninhados, textos e listas com limites.
- Limites gerais: 500 arquivos, 20 mil itens percorridos, 20 níveis, 256 MiB por arquivo, 1 GiB lido no total e
  270 segundos por execução, abaixo dos 300 segundos do perfil `host-safe`; até 100 campos por formato e 120 por
  arquivo.
- Todo texto extraído (e todo nome de arquivo) tem caracteres de controle e invisíveis escapados antes de ir ao
  terminal, ao JSON e ao ATROX, o que impede sequências de terminal e texto bidirecional enganoso.
- Arquivo malformado vira observação, nunca exceção: os testes cortam e corrompem os exemplos byte a byte.
- O resultado reúne dados pessoais. Trate a saída e os arquivos exportados como informação sensível.
- Sem `shell`, sem `subprocess`, sem `eval`.

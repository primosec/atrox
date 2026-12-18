# Padrão de ferramentas do ATROX

Este documento define como organizar e descrever uma ferramenta para que o ATROX a reconheça, classifique e
execute corretamente. Ele distingue o que **já funciona** do que está **planejado** e ainda não é lido pelo
ATROX.

## 1. Estrutura de diretórios

Monitore uma única pasta raiz. O **primeiro nível abaixo da raiz é a categoria**. Cada ferramenta fica em sua
própria pasta dentro da categoria. O jeito mais rápido de começar é gerar a estrutura com `atrox new-tool`
(seção 8.1).

```text
~/CyberSec/                      pasta monitorada (atrox dirs add ~/CyberSec)
├── Forensics/                   categoria forensics
│   └── hash_identifier/         uma ferramenta
│       ├── atrox-tool.toml      manifesto (obrigatório pelo padrão)
│       ├── main.py              arquivo de entrada
│       ├── README.md            documentação de uso
│       ├── CHANGELOG.md         histórico de versões da ferramenta
│       ├── pyproject.toml       configuração de ruff, mypy e pytest usada pelo CI
│       ├── requirements.txt     dependências (o ATROX não instala, ver seção 7)
│       └── tests/
│           └── test_main.py     testes da ferramenta (o ATROX nunca executa)
├── Recon/
├── Pentest/
├── Exploitation/
├── Network/
├── Malware/
├── Scripts/
└── Reports/
```

Regras:

- O nome da pasta de categoria é comparado sem diferenciar maiúsculas: `Forensics` vira `forensics`.
- Uma pasta com `atrox-tool.toml` é sempre tratada como **uma única ferramenta**. O scanner não desce dentro dela
  procurando outras ferramentas, então `tests/`, `docs/` e módulos internos não poluem o catálogo.
- Não aninhe categorias. Em `Scripts/malware/hash_identifier/`, a categoria detectada é `scripts`, não `malware`.
- A pasta monitorada não deve ser a própria categoria. Se você monitora `~/CyberSec/Scripts`, o primeiro nível
  passa a ser `malware/`, e a classificação muda (ver seção 3).
- Não coloque o código do ATROX, amostras de malware ou dados sensíveis dentro da pasta de ferramentas.

## 2. Categorias válidas

| Pasta ou `category` | Uso | Risco base |
| --- | --- | --- |
| `exploitation` | Exploração em ambiente autorizado | alto |
| `malware` | Código malicioso, amostras, ferramentas que executam ou manipulam amostras | **crítico** |
| `pentest` | Auditoria e testes de intrusão autorizados | médio |
| `recon` | Reconhecimento e coleta de informações | médio |
| `network` | Ferramentas de rede | médio |
| `forensics` | Análise estática, hashes, evidências | baixo |
| `scripts` | Utilitários gerais | baixo |
| `reports` | Modelos e geradores de relatório | baixo |

O nome é normalizado antes da comparação: minúsculas, sem acentos, espaços e `_` viram `-`. Alguns sinônimos
são aceitos e convertidos para a categoria oficial. Quando o sinônimo vem do manifesto, a varredura emite um aviso
para que você corrija o valor.

| Sinônimos aceitos | Categoria |
| --- | --- |
| `exploit`, `exploits`, `exploracao` | `exploitation` |
| `malwares`, `malware-analysis`, `malware-research`, `analise-de-malware` | `malware` |
| `pentesting`, `pen-test`, `penetration-testing` | `pentest` |
| `reconnaissance`, `reconhecimento`, `osint` | `recon` |
| `networking`, `net`, `rede`, `redes` | `network` |
| `forensic`, `forense`, `dfir` | `forensics` |
| `script`, `utils`, `utilities`, `utilitarios` | `scripts` |
| `report`, `reporting`, `relatorio`, `relatorios` | `reports` |

Atenção: `malware-research` é aceito, mas vira `malware`, que é risco **crítico**. Qualquer outro valor não é
reconhecido: o ATROX avisa, usa a pasta de primeiro nível como categoria e, se ela também não for válida,
classifica como "Sem categoria" (risco médio para código executável).

## 3. Risco e onde cada ferramenta pode rodar

O risco é estimado pela categoria e pelo tipo de arquivo:

- Binários (ELF, PE) são no mínimo risco alto.
- Código executável sem categoria reconhecida é risco médio.
- O risco nunca diminui numa reindexação: se você editar o risco para baixo, a próxima varredura o eleva de volta
  ao mínimo da categoria.
- **Risco crítico nunca executa no host.** Toda ferramenta da categoria `malware` só poderá rodar em VM
  descartável, que ainda está em desenvolvimento.

Consequência prática: classifique pela **ação da ferramenta**, não pelo assunto. Um identificador de hashes que
apenas lê arquivos é `forensics`, mesmo que seja usado em pesquisa de malware. Se ele ficar em `malware`, será
risco crítico e nunca poderá ser executado no host.

## 4. Manifesto `atrox-tool.toml` (suportado)

```toml
[tool]
id = "forensics.hash_identifier"
name = "Hash Identifier"
version = "1.0.0"
description = "Calcula hashes e verifica a integridade de arquivos"
category = "forensics"
language = "python"
entrypoint = "main.py"
tags = ["hash", "integridade", "forense"]

[execution]
profile = "host-safe"

[compatibility]
minimum_atrox_version = "0.1.0"

[output]
format = "json"
```

| Campo | Tipo e limite | Efeito |
| --- | --- | --- |
| `tool.id` | `categoria.nome`: minúsculas, dígitos e `_`, até 32 caracteres na categoria e 64 no nome | Identidade estável, única no catálogo e pesquisável. Identificador inválido é descartado com aviso. Identificador já usado por outra ferramenta não é reatribuído, e a varredura avisa. Prefixo diferente da categoria gera aviso. |
| `tool.name` | texto, até 200 caracteres | Nome exibido no catálogo. Sem ele, usa o nome da pasta. |
| `tool.version` | texto, até 200 caracteres | Exibido nos detalhes. |
| `tool.description` | texto, até 4000 caracteres | Exibido nos detalhes. |
| `tool.category` | uma categoria ou sinônimo da seção 2 | Tem prioridade sobre a pasta de primeiro nível. Sinônimo ou valor desconhecido gera aviso. |
| `tool.language` | texto | Usado só quando a linguagem do arquivo de entrada não é identificada. A detecção pelo arquivo tem prioridade. |
| `tool.entrypoint` | caminho relativo dentro da pasta, sem `..` | Define o arquivo executado e o arquivo cujo hash é fixado. |
| `tool.tags` | lista com até 32 itens de até 40 caracteres: minúsculas, dígitos, `.`, `_`, `-` | Tag com caractere inválido é descartada. Mais de 32 itens ou item acima de 40 caracteres invalida o manifesto. |
| `execution.profile` | slug de um perfil existente | Exibido nos detalhes como **perfil sugerido, não aprovado**. Nunca é aplicado automaticamente. Ver seção 5. Perfil inexistente é descartado com aviso. Perfil de host sugerido para ferramenta de risco crítico gera aviso. |
| `execution.requires_confirmation` | booleano | **Ignorado.** A confirmação é sempre obrigatória. O valor `false` gera aviso. |
| `compatibility.minimum_atrox_version` | `MAIOR.MENOR.CORREÇÃO`, por exemplo `0.1.0` | Se for maior que a versão instalada, a execução é bloqueada com mensagem clara e a varredura avisa. Formato inválido é descartado com aviso. |
| `output.format` | somente `"json"` | Liga o resultado estruturado (seção 4.2). Outro valor é descartado com aviso. |

Regras do arquivo:

- Codificação UTF-8, no máximo 64 KiB, TOML válido.
- Manifesto inválido (tipo errado, texto acima do limite, entrypoint fora da pasta) é descartado inteiro, e a
  ferramenta é catalogada só pelos dados detectados.
- Seções conhecidas: `[tool]`, `[execution]`, `[compatibility]`, `[[parameters]]` (seção 4.1) e `[output]`
  (seção 4.2).
- Seções e campos desconhecidos são ignorados **com aviso na varredura**, por exemplo "Seção [atrox]
  desconhecida no manifesto" ou "Campo execution.execution_profile desconhecido". Cada manifesto gera no máximo 20
  avisos de estrutura.
- Os avisos aparecem no relatório final de `atrox scan` e na aba "Avisos do manifesto" do aplicativo. Aviso não
  impede o cadastro: a ferramenta é catalogada com os dados válidos.
- Se `entrypoint` não for declarado, o ATROX procura, nesta ordem: `main.py`, `__main__.py`, `app.py`, `run.py`,
  `cli.py`, `run.sh`, `main.sh`, `start.sh`, `index.js`, `main.js`, `cli.js`, `main.rb`, `main.ps1`, `run.ps1`,
  `main.go`, `src/main.py`, `src/main.rs`. Declare sempre o entrypoint para não depender dessa heurística.

### 4.1 Parâmetros tipados `[[parameters]]`

Cada bloco `[[parameters]]` declara uma entrada da ferramenta. O ATROX monta um formulário na revisão de execução
do aplicativo e aceita `--param nome=valor` na CLI, no lugar de argumentos digitados à mão.

```toml
[[parameters]]
name = "file"
label = "Arquivo para analisar"
type = "file"
flag = "--file"
required = true

[[parameters]]
name = "algorithm"
label = "Algoritmo"
type = "choice"
choices = ["sha256", "sha1", "md5"]
default = "sha256"
flag = "--algorithm"

[[parameters]]
name = "uppercase"
label = "Hash em maiúsculas"
type = "flag"
flag = "--uppercase"
```

| Campo | Regra |
| --- | --- |
| `name` | Obrigatório. Minúsculas, dígitos e `_`, até 32 caracteres, único na ferramenta. É o nome usado em `--param`. |
| `type` | Obrigatório: `file`, `directory`, `text`, `integer`, `choice` ou `flag`. |
| `label` | Texto exibido no formulário, até 80 caracteres. Sem ele, usa `name`. |
| `flag` | Forma longa (`--arquivo`), única na ferramenta. Sem `flag`, o parâmetro é posicional. Obrigatório para `type = "flag"`. |
| `required` | `true` ou `false` (padrão). Um `flag` nunca é obrigatório. |
| `default` | Valor usado quando nada é informado. Precisa ser válido para o tipo. |
| `choices` | Somente para `choice`: de 1 a 32 opções distintas, até 64 caracteres cada. |
| `minimum`, `maximum` | Somente para `integer`. |
| `description` | Ajuda exibida no formulário, até 200 caracteres. |

Como os valores são validados e passados:

| Tipo | Validação | Argumento gerado |
| --- | --- | --- |
| `file` | Caminho absoluto de um arquivo que existe no momento do plano | `--file=/caminho/amostra.bin` |
| `directory` | Caminho absoluto de um diretório que existe no momento do plano | `--dir=/caminho/pasta` |
| `text` | Até 4096 caracteres, sem byte nulo | `--alvo=10.0.0.5` |
| `integer` | Inteiro, dentro de `minimum` e `maximum` | `--count=3` |
| `choice` | Uma das `choices`, exatamente | `--algorithm=md5` |
| `flag` | `true` ou `false` (aceita também `sim`, `nao`, `1`, `0`, `on`, `off`) | `--uppercase` quando verdadeiro, nada quando falso |

Regras de segurança:

- Cada valor vira **um único argumento** do processo, sem shell. Com `flag`, o formato é sempre `--flag=valor`;
  por isso um valor como `--exec=id` nunca é interpretado como outra opção. A ferramenta precisa aceitar a forma
  `--flag=valor`, o que `argparse`, `click` e `getopt_long` fazem por padrão.
- Valor de parâmetro posicional não pode começar com `-`.
- Um posicional opcional sem `default` só pode ser o último posicional, para que nenhum valor mude de posição.
- Os argumentos são montados na ordem de declaração. Argumentos livres, se houver, vêm depois.
- Parâmetro obrigatório ausente, valor inválido, parâmetro desconhecido ou informado duas vezes, e arquivo ou
  diretório inexistente **bloqueiam o plano** com a mensagem do problema.
- Os valores aparecem no plano de execução com segredos ocultos (por exemplo `--password=[REDACTED]`), mas o
  processo recebe o valor real. Prefira receber o caminho de um arquivo com o segredo.
- Um bloco inválido (tipo desconhecido, nome repetido, `choices` vazio, `default` incompatível) **descarta todos
  os parâmetros** da ferramenta com aviso na varredura, porque um conjunto parcial geraria um comando diferente do
  declarado. A ferramenta continua catalogada e executável com argumentos livres.
- Os parâmetros são atualizados a cada varredura. Eles só moldam os argumentos que você vê e confirma no plano;
  não autorizam execução e não mudam o hash revisado.

### 4.2 Resultado estruturado `[output]`

Com `[output] format = "json"`, a ferramenta pode devolver campos que o ATROX exibe separados da saída de texto,
na seção "Resultado (produzido pela ferramenta)" da sessão de execução, de `atrox run` e da página da ferramenta.

```python
import json
import os

result = {"SHA-256": digest, "Comparação": "confere"}
target = os.environ.get("ATROX_RESULT_FILE")
if target:
    with open(target, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False)
```

Contrato:

- A cada execução o ATROX cria um arquivo vazio e exclusivo, com permissão `0600`, em uma pasta privada `0700`
  dos dados do ATROX, e passa o caminho na variável `ATROX_RESULT_FILE`. A variável só existe quando a seção
  está declarada. Verifique se ela existe para que o script também rode fora do ATROX.
- Grave **um objeto JSON** em UTF-8, com no máximo 64 KiB. Cada chave vira um campo, na ordem do objeto. Texto é
  exibido como está; números, booleanos, `null`, listas e objetos aparecem como JSON compacto.
- Tudo é exibido somente como texto: sem HTML, Markdown, links ou markup do terminal. Sequências de terminal e
  caracteres de controle são removidos, e segredos aparentes são mascarados (por exemplo uma chave `api_token` ou
  um valor `password=...`).
- Limites: 50 campos, nome com até 64 caracteres e valor com até 2000. Campos além do limite e nomes vazios são
  descartados com aviso no resultado; textos longos são encurtados com `...`.
- O ATROX lê o arquivo depois que o processo termina, mesmo em falha, cancelamento ou timeout, e o apaga em
  seguida. O arquivo nunca é executado nem interpretado como código.
- Resultado ausente, inválido (não é objeto JSON em UTF-8), maior que 64 KiB ou substituído por link simbólico,
  pipe ou outro tipo de arquivo é descartado, e a execução registra o motivo. O resultado da ferramenta nunca
  muda o status da execução, que continua vindo do código de saída.
- Os campos ficam no histórico criptografado junto da execução. Não grave segredos no resultado: a redação é uma
  rede de proteção, não um cofre.
- O resultado é da ferramenta. A integridade do arquivo de entrada, conferida pelo ATROX, aparece à parte, na
  linha "Integridade". Não chame um campo de "Integridade" para não confundir as duas coisas.

## 5. O manifesto nunca autoriza execução

O manifesto é conteúdo não confiável: qualquer pasta copiada para o diretório de ferramentas, como um repositório
baixado, pode declarar o que quiser. Por isso:

- `execution.profile` é apenas uma **sugestão**. O ATROX nunca associa o perfil automaticamente. Nos detalhes
  (`atrox tools show <id>`, painel ou página da ferramenta) ele aparece como "sugestão do manifesto, não
  aprovada".
- `requires_confirmation = false` nunca dispensa a confirmação.
- A autorização acontece somente na revisão: ao aprovar a sugestão (`atrox tools approve <id>` ou botão
  **Revisar e aprovar**) ou ao associar qualquer perfil (`atrox tools profile <id> host-safe`), o ATROX pede
  confirmação, calcula e **fixa o SHA-256 do arquivo de entrada**. O botão abre o seletor de perfil já com a
  sugestão marcada, e a caixa "Revisei esta ferramenta" continua obrigatória.
- Se o arquivo de entrada mudar depois disso, a execução é bloqueada e a próxima varredura revoga o perfil.

## 6. Ciclo de vida de uma ferramenta

1. **Descoberta:** `atrox scan` cataloga a ferramenta. Nada é executado, importado ou instalado.
2. **Revisão:** você confere os avisos da varredura, lê o código e o README e aprova o perfil sugerido ou
   associa outro. O hash do entrypoint é fixado.
3. **Execução:** o ATROX mostra o plano completo (executável, argumentos, diretório, isolamento, rede, limites,
   risco, avisos) e exige confirmação.
4. **Alteração:** qualquer mudança no entrypoint bloqueia a execução até uma nova revisão.

## 7. Requisitos para o código da ferramenta

O executor roda a ferramenta com restrições. Escreva o script assumindo que:

| Restrição | Consequência para o script |
| --- | --- |
| Entrada padrão fechada (`/dev/null`) | Não use `input()`, menus interativos nem prompts de senha. Receba tudo por argumentos. |
| Ambiente mínimo | Só variáveis básicas são repassadas (`PATH`, `HOME`, `LANG`, `TERM`, `TZ`, temporários). Tokens em variáveis de ambiente não chegam ao script. `PYTHONIOENCODING=utf-8` é sempre definido, e `ATROX_RESULT_FILE` quando `[output]` está declarada. |
| Diretório de trabalho é a pasta da ferramenta | Use caminhos relativos à pasta da ferramenta ou caminhos absolutos recebidos por argumento. |
| Interpretador do sistema | Python roda com o `python3` do `PATH`, fora de qualquer venv. Prefira a biblioteca padrão. |
| Interpretadores permitidos no `host-safe` | `python3`, `python`, `bash`, `sh`, `pwsh`, `powershell`, `node`, `ruby`, `java`. Binários nativos, Go e Rust ainda não são executáveis. |
| Timeout de 300 s e saída máxima de 1 MiB | Saídas maiores são truncadas. Grave resultados volumosos em arquivo e imprima o caminho. |
| Sem privilégios | Não use `sudo`. O ATROX bloqueia execuções se ele mesmo estiver elevado. |

Boas práticas:

- Use `argparse` com `--help` claro e valide os argumentos. Aceite a forma `--flag=valor`, que é a usada pelos
  parâmetros tipados.
- Resultado em `stdout`, diagnóstico em `stderr`. Código de saída 0 para sucesso e diferente de 0 para falha.
- Nunca receba segredos como argumento: o ATROX oculta padrões conhecidos nos logs, mas o processo ainda os vê.
  Prefira um caminho para um arquivo com permissão 0600.
- Não faça download nem auto-atualização durante a execução.
- Dependências em `requirements.txt` com versões fixadas (`pacote==1.2.3`). O ATROX não instala dependências,
  porque `pip install` executa código do pacote. Prepare o ambiente manualmente e documente no README.

## 8. Checklist de nova ferramenta

- [ ] Estrutura gerada com `atrox new-tool` (seção 8.1) ou criada à mão no mesmo formato.
- [ ] Pasta própria dentro da categoria correta (seção 2), escolhida pela ação da ferramenta.
- [ ] `atrox-tool.toml` com `id`, `name`, `version`, `description`, `category` e `entrypoint`.
- [ ] `id` no formato `categoria.nome`, com o prefixo igual à categoria.
- [ ] Somente as seções `[tool]`, `[execution]`, `[compatibility]`, `[[parameters]]` e `[output]`, com nomes de
  campos exatos.
- [ ] Resultado relevante gravado como objeto JSON em `ATROX_RESULT_FILE`, quando `[output]` estiver declarada.
- [ ] Cada entrada do script declarada em `[[parameters]]`, com o tipo mais restrito possível (`choice` e
  `integer` em vez de `text` sempre que der).
- [ ] `atrox scan` sem avisos do manifesto para esta ferramenta.
- [ ] Script sem entrada interativa, com `argparse` e códigos de saída corretos.
- [ ] Sem segredos em argumentos ou no código.
- [ ] `README.md` com propósito, uso, exemplos e escopo autorizado.
- [ ] `tests/` com testes da própria ferramenta, sem acesso à rede.
- [ ] `pyproject.toml` com a configuração de `ruff`, `mypy` e `pytest`: o CI roda os três na pasta de cada
  ferramenta e reprova ferramenta sem esse arquivo.
- [ ] `CHANGELOG.md` próprio com `## [Não lançado]` e a seção da versão do manifesto; tags no formato
  `pasta-da-ferramenta/vX.Y.Z` (veja [releases.md](releases.md)).
- [ ] Nome de pasta único entre todas as categorias, porque ele forma a tag da ferramenta.
- [ ] Revisão do código e `atrox tools approve <id>` (ou associação de perfil) antes da primeira execução.

### 8.1 Gerar a estrutura com `atrox new-tool`

```bash
atrox new-tool forensics hash_identifier --description "Calcula hashes e verifica a integridade de arquivos"
atrox new-tool recon dns-probe --root ~/CyberSec --name "DNS Probe"
```

| Argumento ou opção | Regra |
| --- | --- |
| `CATEGORIA` | Uma categoria da seção 2 ou um sinônimo aceito. `uncategorized` e valores desconhecidos são recusados. |
| `NOME` | Nome da pasta: minúsculas sem acento, dígitos, `-` ou `_`, começando por letra, até 48 caracteres. Vira o nome do `tool.id` com `-` trocado por `_` (`dns-probe` gera `recon.dns_probe`) e o prefixo das tags (`dns-probe/vX.Y.Z`). |
| `--root`, `-r` | Pasta raiz monitorada. Sem ela, o ATROX usa o único diretório monitorado; com nenhum ou com vários, pede a opção. Uma pasta **dentro** de um diretório monitorado é recusada, porque o primeiro nível abaixo da raiz é a categoria. |
| `--name`, `-n` | Nome exibido, até 80 caracteres: letras, dígitos, espaço e `. , : ( ) + / - _`. Sem ele, vem do nome da pasta (`hash_identifier` vira `Hash Identifier`). |
| `--description`, `-d` | Descrição de uma linha, até 500 caracteres. Sem ela, o manifesto recebe um texto provisório e o comando avisa para editá-lo. |

O comando cria, sem executar nem instalar nada:

```text
<raiz>/<Categoria>/<nome>/
├── atrox-tool.toml      id, nome, versão 0.1.0, categoria, perfil sugerido, ATROX mínimo, um parâmetro e [output]
├── main.py              argparse, TOOL_ID, TOOL_NAME, TOOL_VERSION, saída em stdout e em ATROX_RESULT_FILE
├── README.md            uso, parâmetros, escopo autorizado, fluxo no ATROX e validação
├── CHANGELOG.md         seções [Não lançado] e [0.1.0] com a data de hoje
├── pyproject.toml       ruff, mypy strict e pytest com a mesma configuração do CI
├── requirements.txt     vazio: só biblioteca padrão
└── tests/
    ├── __init__.py
    ├── conftest.py      bloqueia acesso à rede durante os testes
    └── test_main.py     manifesto igual ao código, CHANGELOG, resultado JSON e leitura pelo ATROX sem avisos
```

O exemplo gerado já passa em `ruff format --check . && ruff check . && mypy && pytest` e é catalogado por
`atrox scan` sem nenhum aviso do manifesto. Substitua `analyze` e o parâmetro `target` pela lógica real da
ferramenta.

Regras de segurança:

- Somente arquivos locais são criados, com permissão `0644` e pastas `0755`, sem bit de execução. Nada é
  executado, importado ou instalado, e o perfil continua sendo só uma sugestão até a revisão.
- O perfil sugerido segue o risco base da categoria: `host-safe` para risco baixo, médio e alto e
  `malware-analysis-vm` para `malware`, que é risco crítico e nunca executa no host. O comando avisa quando a
  categoria é crítica.
- Uma pasta existente nunca é sobrescrita. O comando recusa o nome se ele já existir em **qualquer** categoria da
  raiz (o nome da pasta forma a tag da ferramenta) ou se o `tool.id` já estiver no catálogo.
- Se a pasta da categoria já existe com outra grafia (`recon`, `Recon` ou um sinônimo como `OSINT`), ela é
  reutilizada. Pasta de categoria que seja link simbólico ou arquivo é recusada, para que nada seja gravado fora
  da raiz.
- Os arquivos são criados com escrita exclusiva, sem seguir links. Se algo falhar no meio (disco cheio, permissão,
  Ctrl+C), o ATROX remove somente o que ele mesmo criou.
- Nome exibido e descrição não aceitam quebra de linha, caracteres de controle nem caracteres invisíveis, como
  espaço de largura zero e inversão de direção do texto, que esconderiam conteúdo no código gerado. A descrição
  nunca entra no código Python.
- A criação fica registrada na auditoria como "Ferramenta gerada", com o identificador e a pasta.

## 9. Extensões planejadas (ainda não lidas pelo ATROX)

As extensões abaixo fazem parte do padrão alvo e ainda não existem no ATROX.

| Extensão | Finalidade | Regra de segurança prevista |
| --- | --- | --- |
| Ambiente por ferramenta | Criar um venv isolado a partir do `requirements.txt` | Somente por ação explícita do usuário, com aviso de que a instalação executa código de terceiros. |

O perfil sugerido em `execution.profile` continuará sendo apenas sugestão mesmo depois dessas extensões.

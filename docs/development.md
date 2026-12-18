# Desenvolvimento

Guia para quem mantém ou estende o ATROX. Leia antes [architecture.md](architecture.md) e
[threat-model.md](threat-model.md).

## 1. Ambiente

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install --editable ".[dev]"
```

O extra `dev` inclui PySide6, pytest, pytest-cov, mypy e ruff. Para gerar binários acrescente `build`:
`pip install --editable ".[dev,build]"`.

Alternativa: `./run.sh --mode gui --format source --no-launch` prepara o mesmo `.venv` com o extra `gui`.

## 2. Comandos de qualidade

```bash
.venv/bin/ruff check .
.venv/bin/ruff format .
.venv/bin/mypy
.venv/bin/mypy --strict --explicit-package-bases installer packaging/build.py packaging/release_check.py \
    packaging/repository_check.py
.venv/bin/python packaging/release_check.py versions
.venv/bin/pytest
.venv/bin/pytest --cov --cov-report=term-missing
.venv/bin/pytest -m "not gui"
```

Todos precisam passar antes de qualquer entrega. O CI do GitHub roda as mesmas verificações, mais as de cada
ferramenta em `CyberSec/` e o bloqueio de arquivos proibidos; detalhes, versionamento e o processo de
lançamento estão em [releases.md](releases.md).

## 3. Padrões de código

| Regra | Detalhe |
| --- | --- |
| Versão | Python 3.11 ou superior. `from __future__ import annotations` em todo módulo |
| Comentários | Zero comentários e zero docstrings. O código se explica por nomes claros, funções pequenas e tipos |
| Tipagem | Completa. `mypy --strict` sem erros e sem `type: ignore` |
| Estilo | `ruff` com as regras do `pyproject.toml`, linha máxima de 120 caracteres, sem importações relativas |
| Imutabilidade | Entidades e DTOs com `dataclass(frozen=True, slots=True)`; alterações via `dataclasses.replace` |
| Portas | `typing.Protocol` no `domain` ou na `application`; implementações na `infrastructure` |
| Datas | `datetime.now(UTC)`; conversão para horário local somente na apresentação |
| Erros | Exceções de domínio herdam de `AtroxError` com mensagem em português; sem stack trace para o usuário |
| Processos | Lista de argumentos, nunca `shell=True`, `os.system`, `eval`, `exec` ou `pickle` de dados externos |
| Arquivos | Dados com permissão `0600`, diretórios `0700`, escrita atômica para arquivos de estado |
| Segredos | Nunca em log; mensagens de auditoria passam pelo `SecretRedactor`; chaves em `bytearray` zerado após uso |
| Texto | Português com acentuação correta, sem emojis e sem travessão longo |
| Honestidade | Funcionalidade inexistente aparece como "Em desenvolvimento"; nenhuma função fictícia |

## 4. Organização dos testes

```text
tests/
├── conftest.py
├── fakes/            implementações em memória das portas (repositórios, relógio, runner, hipervisor)
├── unit/
│   ├── domain/       políticas e entidades
│   ├── application/  casos de uso com fakes
│   ├── presentation/ CLI
│   └── installer/    assistente de instalação
├── integration/      SQLite/SQLCipher reais, sistema de arquivos, subprocessos
└── security/         requisitos de segurança verificáveis
```

- Nomes de arquivo de teste são únicos em todo o projeto (o pytest não usa pacotes em `tests/`).
- Marcadores: `unit`, `integration`, `security`, `gui`, declarados no `pyproject.toml` com `--strict-markers`.
- Testes não acessam a rede, não dependem do diretório pessoal real (use `tmp_path` e `ATROX_HOME`) e não exigem
  root.
- Testes de segurança cobrem, no mínimo: scanner nunca executa, execução recusada quando elevado, argumentos em
  lista, segredos fora dos logs, permissões restritas, banco criptografado ilegível como SQLite comum, VM de
  malware sem rede por padrão e ausência de afirmações de isolamento não verificadas.

## 5. Como adicionar uma migração

As migrações ficam em `src/atrox/infrastructure/persistence/migrations/` e usam `PRAGMA user_version`. A versão
atual do esquema é 5: `m0001_initial.py` cria o esquema, `m0002_tool_manifest.py` adiciona os campos do
manifesto v1 (`manifest_id` com índice único parcial, `suggested_profile` e `minimum_atrox_version`),
`m0003_tool_parameters.py` adiciona `parameters`, um array JSON validado por `CHECK`, e
`m0004_profile_approval.py` adiciona `profile_approved_at`, a data em que o perfil foi aprovado, e
`m0005_structured_output.py` adiciona `tools.output_format` e, em `execution_history`, `result_status`,
`result_fields` (array JSON validado por `CHECK`) e `result_truncated`. Use estas como referência.

1. Crie `mNNNN_descricao.py` com o próximo número, definindo `VERSION` e `STATEMENTS`:

   ```python
   from __future__ import annotations

   VERSION = 6

   STATEMENTS: tuple[str, ...] = (
       "ALTER TABLE tools ADD COLUMN archived_at TEXT",
       "CREATE INDEX idx_tools_archived_at ON tools (archived_at)",
   )
   ```

2. Registre a migração na tupla `MIGRATIONS` de `migrator.py`.
3. Nunca altere uma migração já publicada; crie sempre uma nova.
4. Preserve os dados: prefira `ALTER TABLE ... ADD COLUMN` com padrão; para mudanças estruturais, crie a tabela
   nova, copie os dados e troque os nomes na mesma migração.
5. Atualize repositórios, entidades e testes de integração (banco novo e banco migrado a partir da versão
   anterior).

Cada migração roda em transação e atualiza `user_version` ao final. Um banco com versão maior que a suportada é
recusado com erro explícito.

## 6. Como adicionar um comando à CLI

1. Crie ou edite um módulo em `src/atrox/presentation/cli/commands/`.
2. Defina um `typer.Typer(name=..., help=...)` para grupos ou registre funções com `root.command(...)`.
3. Obtenha serviços do contexto da CLI (que encapsula o `Container`); nunca importe `infrastructure`.
4. Converta argumentos em DTOs da `application` e exiba o resultado com os formatadores Rich existentes.
5. Trate `AtroxError` com a mensagem ao usuário e código de saída diferente de zero.
6. Ações destrutivas exigem confirmação explícita (`--yes` apenas em uso não interativo consciente).
7. Escreva testes em `tests/unit/presentation/cli/` com o `CliRunner` do Typer e fakes.

## 7. Como adicionar uma página à GUI

1. Crie um subpacote em `src/atrox/presentation/gui/pages/<nome>/` com a página (widget) e, se necessário, um
   presenter em `presenters/` que concentra a lógica sem depender de widgets.
2. Registre a página na navegação lateral (`navigation.py`).
3. Operações demoradas (varredura, execução, backup, consultas ao hipervisor) rodam em tarefas do `QThreadPool`
   via `workers/`. A thread de interface nunca bloqueia.
4. Use o tema em `resources/styles/dark.qss` e os componentes de `widgets/`; cores de alerta somente para riscos e
   falhas.
5. Estados vazios e funcionalidades futuras exibem mensagens claras ("Em desenvolvimento"); nada de botões
   decorativos.
6. A página não acessa SQL, `subprocess` nem arquivos diretamente: tudo passa pelos serviços.

## 8. Instalador e empacotamento

- `installer/` usa somente a biblioteca padrão, pois roda antes do `.venv` existir. Não importe `atrox` nem
  dependências de terceiros nele.
- Toda chamada de processo usa `installer.process.CommandRunner` com lista de argumentos.
- Novas perguntas ao usuário passam por `installer.prompts.Prompter`, que trata o modo não interativo e o fim de
  entrada.
- `packaging/build.py` também é stdlib e chama o PyInstaller como módulo. Ao adicionar dependências com módulos
  carregados dinamicamente ou bibliotecas nativas, inclua `--hidden-import` ou `--collect-binaries` no alvo.
- Teste os binários em uma máquina limpa de cada sistema suportado antes de publicar.

## 9. O que nunca vai para o repositório

O `.gitignore` cobre, entre outros: `.venv/`, `.atrox/`, `build/`, `dist/`, caches, bancos (`*.db`, `*.sqlite`),
`vault.json`, logs, backups, relatórios e exportações locais, chaves e certificados, arquivos `.env`, capturas
de rede, dumps de memória, imagens de VM, amostras e configurações de IDE. Antes de propor mudanças, confira que
nenhum arquivo desses tipos foi adicionado.

# Arquitetura

Este documento descreve a organização do código do ATROX, a regra de dependência entre camadas, os principais
fluxos de dados e o modelo de threads. Para o modelo de ameaças, consulte [threat-model.md](threat-model.md).

## 1. Visão geral

O ATROX segue Clean Architecture. As regras de negócio não conhecem banco, sistema de arquivos, Qt, Typer ou
libvirt: elas dependem de portas (`typing.Protocol`) implementadas por adaptadores de infraestrutura.

```text
            +-----------------------------------------------+
            |  presentation                                 |
            |    cli (Typer + Rich)     gui (PySide6)       |
            +----------------------+------------------------+
                                   |
                                   v
            +-----------------------------------------------+
            |  application                                  |
            |    casos de uso (services), DTOs, sessão,     |
            |    configurações, cancelamento                |
            +----------------------+------------------------+
                                   |
                                   v
            +-----------------------------------------------+
            |  domain                                       |
            |    entidades, objetos de valor, portas,       |
            |    políticas puras, erros                     |
            +-----------------------------------------------+
                                   ^
                                   | implementa as portas
            +----------------------+------------------------+
            |  infrastructure                               |
            |    SQLCipher/SQLite, Argon2, scanner, hash,   |
            |    processos, virsh, logging, TOML            |
            +-----------------------------------------------+

            bootstrap (composition root) instancia e conecta tudo
```

## 2. Camadas

| Camada | Pacote | Responsabilidade | Pode importar |
| --- | --- | --- | --- |
| Domínio | `atrox.domain` | Entidades imutáveis, objetos de valor, portas, políticas puras (`RiskAssessor`, `IsolationPolicy`, `PasswordPolicy`, `LockoutPolicy`, `SecretRedactor`, `ensure_within`), hierarquia de erros `AtroxError` | Somente a biblioteca padrão |
| Aplicação | `atrox.application` | Casos de uso (`AuthService`, `ScanService`, `CatalogService`, `ExecutionService`, `LabService`, `ReportService`, `BackupService`, `DashboardService`, `SettingsService`, `AuditService`, `ToolOverviewService`, `ToolScaffoldService`), gerador de ferramentas (`scaffold/`), `Session`, `AppSettings`, DTOs | `domain` |
| Infraestrutura | `atrox.infrastructure` | Adaptadores concretos das portas | `domain`, `application` |
| Apresentação | `atrox.presentation` | CLI e GUI. Convertem entrada do usuário em DTOs e exibem resultados | `application`, `domain`, `bootstrap` |
| Bootstrap | `atrox.bootstrap` | `build_container()` cria e conecta todas as dependências | Todas |

### Regra de dependência

Dependências apontam sempre para dentro. Em particular:

- `domain` não importa nada fora de si mesmo.
- `application` não conhece SQLite, Qt, Typer, `subprocess` nem `virsh`.
- `presentation` nunca importa `infrastructure` diretamente; obtém serviços do `Container`.
- Importações relativas são proibidas (`ruff` com `ban-relative-imports = "all"`).

### Convenções de modelagem

- Entidades e DTOs são `dataclass(frozen=True, slots=True)`. Alterações via `dataclasses.replace`.
- Portas são `Protocol` com tipagem estrutural.
- Datas são `datetime` com fuso UTC. A apresentação converte para o horário local.
- Erros esperados herdam de `AtroxError` e carregam mensagem em português apresentável ao usuário.

## 3. Composition root

`src/atrox/bootstrap/container.py` é o único ponto que conhece todas as implementações:

1. Resolve os caminhos (`resolve_app_paths()`, respeitando `ATROX_HOME`) e cria diretórios privados.
2. Carrega configurações TOML (`TomlSettingsStore`) e configura logging com rotação e redação de segredos.
3. Instancia adaptadores: relógio, hasher de arquivos, scanner, gateway de virtualização, Argon2, cofre,
   gateway do banco, runner de processos, resolvedor de interpretadores, ambiente mínimo, stores de logs,
   relatórios e exportações.
4. Instancia os serviços de aplicação com essas dependências e devolve um `Container` imutável.

CLI e GUI chamam `build_container()` uma vez por processo. Testes montam os serviços com fakes em memória.

## 4. Sessão, banco e cofre

- `AuthService` lê o cofre (`vault.json`) antes de existir qualquer conexão com o banco. O cofre guarda o hash
  Argon2id da senha, o salt e os parâmetros da KDF, o modo de criptografia e o estado de bloqueio.
- No login a senha é verificada, a chave do banco é derivada com Argon2id (salt próprio) e entregue como
  `bytearray` ao `SqliteDatabaseGateway`, que abre o banco e aplica as migrações pendentes.
- A `Session` mantém o `Database` aberto. Cada `UnitOfWork` abre uma conexão própria (conexões SQLite não são
  compartilhadas entre threads) com `foreign_keys=ON`, `journal_mode=WAL`, `busy_timeout=5000`,
  `secure_delete=ON` e `trusted_schema=OFF`.
- `lock()` e `logout()` fecham o banco e zeram a cópia da chave.

## 5. Fluxo de varredura

```text
usuário -> dirs add -> ScanService.add_directory -> ensure_within / validação -> repositório
usuário -> scan     -> ScanService.scan(control, listener)
                         |
                         +-> FilesystemScanner.discover(raiz, ScanOptions)
                         |     percorre sem seguir symlinks, detecta ciclos (st_dev, st_ino),
                         |     ignora nomes configurados, lê atrox-tool.toml como metadado,
                         |     classifica linguagem por extensão e cabeçalho, calcula SHA-256
                         |     do arquivo de entrada até o limite configurado
                         |
                         +-> RiskAssessor.assess(descoberta, categoria)
                         +-> upsert por source_path (sem duplicar)
                         +-> hash diferente do catalogado => perfil revogado + auditoria
                         +-> ScanReport (novos, atualizados, inalterados, ignorados, erros)
```

O scanner nunca executa, importa, altera ou baixa arquivos. `ScanControl` permite pausar e cancelar entre
arquivos; o `listener` recebe progresso para a barra da GUI ou para a saída da CLI.

## 6. Fluxo de execução

```text
ExecutionRequest(tool_id, profile_id, argumentos)
        |
        v
ExecutionService.plan()
  - carrega ferramenta e perfil
  - bloqueios: sem perfil, perfil "inspect-only", perfil isolado em desenvolvimento,
    risco crítico no host, processo elevado, interpretador não permitido,
    hash divergente, argumentos demais ou longos demais, caminho fora da raiz
  - avisos: execução no host, risco alto
  - monta CommandSpec (executável resolvido, argumentos em lista, diretório,
    ambiente mínimo, timeout, limite de saída)
        |
        v
ExecutionPlan exibido ao usuário (comando, argumentos redigidos, rede, pastas, limites, riscos)
        |
        v  confirmação explícita (confirmed=True)
ExecutionService.execute()
  - recalcula o plano (proteção contra TOCTOU)
  - registra ExecutionRecord RUNNING e auditoria
  - SubprocessRunner: shell=False, nova sessão ou grupo de processos, leitura de stdout
    e stderr em threads, timeout, limite de saída, cancelamento que encerra a árvore
  - log por execução em arquivo; no banco apenas caminho e metadados
  - registra status final, código de saída e auditoria
```

## 7. Laboratórios

`LabService` usa a porta `HypervisorGateway`. No Linux a implementação chama `virsh` com lista de argumentos e
timeout e interpreta o XML do domínio com um parser seguro. No Windows e em sistemas sem libvirt, um gateway nulo
reporta "plataforma sem suporte". `IsolationPolicy` avalia rede (bridge, direct, NAT, user, isolada), pastas
compartilhadas, clipboard e USB. Uma VM com finalidade de análise de malware e achado crítico não é iniciada.

## 8. Modelo de threads

| Interface | Modelo |
| --- | --- |
| CLI | Thread principal. Varreduras e execuções rodam em sequência, com Ctrl+C mapeado para cancelamento |
| GUI | A thread de interface só desenha e reage a eventos. Varreduras, execuções, backups e consultas ao hipervisor rodam em tarefas `QRunnable` no `QThreadPool`, que emitem sinais Qt para atualizar a interface |
| Executor | `SubprocessRunner` usa threads auxiliares para bombear stdout e stderr sem bloquear e respeitar o limite de saída |
| Banco | Uma conexão por `UnitOfWork`, aberta e fechada na thread que a usa |

Regras: serviços não dependem de widgets; nenhuma operação demorada roda na thread de interface; nenhum objeto
de conexão cruza threads.

## 9. Instalador e empacotamento

O diretório `installer/` contém o assistente de instalação, escrito somente com a biblioteca padrão porque roda
antes de existir o ambiente virtual. Ele é independente de `atrox` e segue as mesmas regras de código.

```text
run.sh / run.ps1 -> localizam Python 3.11+ e recusam root/Administrador
        |
        v
python -m installer
  cli_args          argumentos do inicializador e repasse ao ATROX
  platform_probe    SO, distribuição, arquitetura, Python, display, elevação
  state             .atrox/install.toml (escrita atômica, 0600)
  setup_wizard      perguntas, resumo, confirmação
  venv_manager      cria ou reutiliza .venv e instala o projeto
  builder           chama packaging/build.py (PyInstaller)
  shortcuts         atalho opcional no menu
  launcher          inicia o ponto de entrada escolhido
  uninstaller       remoção com confirmação forte para dados do usuário
```

`packaging/build.py` gera os binários a partir de `packaging/entrypoints/`. Detalhes em
[installation.md](installation.md).

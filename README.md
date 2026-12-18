# ATROX

<p align="center">
  <img src="docs/images/logo-atrox.png" alt="Logo do ATROX" width="480">
</p>

Central local de operações de Cybersecurity. O ATROX organiza ferramentas, scripts e laboratórios de pentest e
análise de malware em um catálogo protegido por senha, executa ferramentas somente por meio de perfis explícitos e
revisados, administra VMs de laboratório via QEMU/KVM e registra histórico, auditoria e relatórios.

O ATROX é local-first: não exige conta, servidor remoto, nuvem, Docker nem conexão com a internet para funcionar.
Pode ser usado como aplicativo desktop (Qt) ou pela linha de comando, a partir do código-fonte ou como binário
standalone, em Linux e Windows.

> Estado do projeto: alfa (0.1.0). Interfaces, comandos e formato de dados ainda podem mudar.

## Sumário

1. [Princípios de segurança](#princípios-de-segurança)
2. [Funcionalidades](#funcionalidades)
3. [Requisitos](#requisitos)
4. [Início rápido](#início-rápido)
5. [Modos de uso](#modos-de-uso)
6. [Visão geral da CLI](#visão-geral-da-cli)
7. [Onde ficam os dados](#onde-ficam-os-dados)
8. [Desenvolvimento](#desenvolvimento)
9. [Estrutura do projeto](#estrutura-do-projeto)
10. [Remoção](#remoção)
11. [Documentação](#documentação)
12. [Licença](#licença)

## Princípios de segurança

- **Nada é executado automaticamente.** O scanner apenas lê metadados e calcula SHA-256. Nunca executa, importa,
  altera ou baixa arquivos.
- **Execução somente com perfil e confirmação.** Toda execução exige perfil associado, revisão do plano (comando,
  argumentos, diretório, rede, limites, riscos) e confirmação explícita. O plano é recalculado no momento da
  execução para evitar TOCTOU.
- **Integridade verificada.** Se o hash do arquivo de entrada muda, o perfil de execução é revogado e a ferramenta
  volta para revisão.
- **Sem privilégios elevados.** O instalador e os scripts `run` recusam root e Administrador, e o executor bloqueia
  qualquer execução de ferramenta quando o processo está elevado.
- **Sem shell.** Processos são iniciados com lista de argumentos, `shell=False`, ambiente mínimo, timeout, limite
  de saída e encerramento do grupo de processos.
- **Dados protegidos em repouso.** Banco SQLite criptografado com SQLCipher, chave derivada da senha com Argon2id.
  Na ausência do SQLCipher, o estado "sem criptografia" é exibido de forma explícita, nunca silenciosa.
- **Malware nunca no host.** Perfis de VM e container permanecem bloqueados até existir integração real com o
  ambiente isolado. Risco crítico nunca roda no host.
- **Honestidade.** O ATROX não afirma isolamento que não verificou e marca como "Em desenvolvimento" o que ainda
  não existe.

Detalhes, limites e modelo de ameaças em [SECURITY.md](SECURITY.md) e [docs/threat-model.md](docs/threat-model.md).

## Funcionalidades

| Módulo | Situação |
| --- | --- |
| Primeiro acesso, login, bloqueio manual e por inatividade, bloqueio progressivo por falhas | Disponível |
| Banco SQLite com SQLCipher, migrações versionadas, backup e restauração verificados | Disponível |
| Diretórios monitorados e scanner sem execução, com pausa e cancelamento | Disponível |
| Catálogo com busca, filtros, tags, favoritos, edição manual e manifesto `atrox-tool.toml` | Disponível |
| Perfis de execução, revisão do plano, console de processos com stdout e stderr separados | Disponível |
| Histórico de execuções e trilha de auditoria com redação de segredos | Disponível |
| Laboratórios QEMU/KVM via libvirt: estado, iniciar, desligar, snapshots, avaliação de isolamento | Disponível (Linux) |
| Relatórios Markdown indexados e exportação do catálogo sem segredos | Disponível |
| Execução isolada em container ou VM (`lab-container`, `vm-lab`, `malware-analysis-vm`) | Em desenvolvimento |
| Terminal interativo completo (PTY) | Em desenvolvimento |
| Catálogo de amostras do Malware Lab | Em desenvolvimento |
| Exportação de relatórios em PDF | Em desenvolvimento |

## Requisitos

| Item | Requisito |
| --- | --- |
| Sistema | Linux x86_64 (prioridade para Arch Linux; Debian, Ubuntu e Fedora suportados) ou Windows 10/11 x64 |
| Python | 3.11 ou superior, com o módulo `venv` (somente para instalação a partir do código-fonte e para gerar binários) |
| Interface gráfica | Sessão X11 ou Wayland no Linux. A CLI funciona sem servidor gráfico |
| Virtualização (opcional) | QEMU/KVM e libvirt com `virsh` no `PATH` (Linux) |
| Espaço em disco | Aproximadamente 400 MB para o ambiente com interface gráfica, mais 200 MB para o build de binários |

## Início rápido

Linux:

```bash
./run.sh
```

Windows (Prompt de Comando ou PowerShell, sem elevação):

```bat
run.cmd
```

Na primeira execução o assistente:

1. Detecta o sistema operacional, a distribuição, a arquitetura, o Python e a presença de interface gráfica.
2. Recusa continuar se estiver rodando como root ou Administrador.
3. Pergunta a interface: `[1] Aplicativo desktop` ou `[2] CLI`. O padrão é o aplicativo quando há interface
   gráfica e a CLI quando não há.
4. Pergunta o formato: `[1] Executar a partir do código-fonte` ou `[2] Gerar binário standalone` para o sistema atual.
5. Mostra um resumo e pede confirmação.
6. Cria (ou reutiliza) o ambiente virtual `.venv`, instala as dependências e, se pedido, gera o binário.
7. Oferece criar um atalho no menu de aplicativos (somente com resposta explícita).
8. Salva a escolha em `.atrox/install.toml` e inicia o ATROX.

Nas execuções seguintes `./run.sh` (ou `run.cmd`) inicia o ATROX diretamente. Argumentos são repassados ao
aplicativo:

```bash
./run.sh doctor
./run.sh scan
./run.sh -- --help
```

Opções do próprio inicializador:

| Opção | Efeito |
| --- | --- |
| `--reconfigure` | Refaz as perguntas e reinstala |
| `--mode gui\|cli` | Define a interface sem perguntar |
| `--format source\|binary` | Define o formato sem perguntar |
| `-y`, `--yes` | Modo não interativo com respostas padrão (nunca apaga dados) |
| `--no-launch` | Instala ou atualiza sem iniciar |
| `--status` | Mostra a instalação registrada |
| `--uninstall` | Remove a instalação com confirmação |

Guia completo em [docs/installation.md](docs/installation.md).

## Modos de uso

| Interface | Código-fonte | Binário standalone |
| --- | --- | --- |
| Aplicativo desktop | `.venv/bin/atrox-gui` (`.venv\Scripts\atrox-gui.exe`) | `dist/atrox-gui/atrox-gui` (`.exe` no Windows), diretório autocontido |
| CLI | `.venv/bin/atrox` (`.venv\Scripts\atrox.exe`) | `dist/atrox` (`dist\atrox.exe`), arquivo único |

- **Código-fonte** é o formato recomendado para desenvolvimento e para quem quer atualizar com frequência.
- **Binário** não depende de Python instalado para rodar. Precisa ser gerado no mesmo sistema operacional em que
  será usado (não há compilação cruzada).
- A CLI tem modo comando (`atrox scan`) e modo interativo (`atrox` sem argumentos), que autentica uma vez por
  sessão.

## Visão geral da CLI

Os grupos abaixo refletem o desenho atual e podem mudar até a versão 1.0. Use `atrox --help` e
`atrox <comando> --help` para a referência exata.

| Comando | Finalidade |
| --- | --- |
| `atrox init` | Primeiro acesso: define a senha e cria banco, cofre e diretórios privados |
| `atrox login` | Autentica e abre o modo interativo |
| `atrox passwd` | Altera a senha de acesso e a chave do banco |
| `atrox doctor` | Diagnóstico: criptografia, permissões, dependências, virtualização |
| `atrox version` | Versão e ambiente |
| `atrox dashboard` | Resumo do catálogo, execuções, laboratórios, alertas e último backup |
| `atrox dirs` | Diretórios monitorados (`list`, `add`, `remove`) |
| `atrox scan` | Varredura dos diretórios monitorados, sem executar nada |
| `atrox tools` | Catálogo (`list`, `show`, `add`, `edit`, `fav`, `unfav`, `profile`, `approve`, `remove`) |
| `atrox new-tool` | Gera a estrutura de uma nova ferramenta no padrão (manifesto, código, README, testes), sem executar nada |
| `atrox profiles` | Perfis de execução e disponibilidade |
| `atrox run` | Revisão do plano e execução controlada de uma ferramenta |
| `atrox history` | Histórico de execuções |
| `atrox audit` | Eventos de auditoria |
| `atrox labs` | Laboratórios QEMU/KVM (`status`, `list`, `machines`, `networks`, `add`, `remove`, `assess`, `start`, `stop`, `snapshots`, `revert`) |
| `atrox reports` | Relatórios Markdown (`create`, `list`, `show`, `export`) |
| `atrox backup` | Backup (`create`, `verify`, `restore`, `export-catalog`) |
| `atrox config` | Configurações (`show`, `set`) |
| `atrox gui` | Abre o aplicativo desktop a partir da CLI (requer o extra `gui`) |

## Onde ficam os dados

O código do ATROX e os dados do usuário ficam sempre separados. Nada de dados pessoais é gravado no diretório
do projeto, exceto `.atrox/install.toml` (preferências de instalação, sem segredos).

| Sistema | Configuração | Dados (banco, cofre, logs, relatórios, exportações, backups) |
| --- | --- | --- |
| Linux | `~/.config/atrox/` (respeita `XDG_CONFIG_HOME`) | `~/.local/share/atrox/` (respeita `XDG_DATA_HOME`) |
| Windows | `%APPDATA%\atrox\` | `%LOCALAPPDATA%\atrox\` |
| Modo portátil | `$ATROX_HOME/config/` | `$ATROX_HOME/data/` |

Defina `ATROX_HOME` para usar um diretório próprio (por exemplo, um volume criptografado ou um ambiente de
testes). Diretórios são criados com permissão `0700` e arquivos com `0600` em sistemas POSIX.

Conteúdo do diretório de dados:

```text
atrox.db        banco SQLite (criptografado com SQLCipher quando disponível)
vault.json      hash Argon2id da senha, salt e parâmetros da KDF, estado de bloqueio
logs/           logs técnicos com rotação e logs de execução por ferramenta
reports/        relatórios Markdown
exports/        exportações do catálogo, sem segredos
results/        arquivos de resultado em trânsito, apagados logo após cada execução
backups/        backups do banco (criptografados com a mesma chave)
```

Perder a senha torna o banco criptografado irrecuperável. Não existe senha padrão nem recuperação por "porta dos
fundos".

## Desenvolvimento

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install --editable ".[dev]"

.venv/bin/pytest
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
.venv/bin/mypy --strict --explicit-package-bases installer packaging/build.py packaging/release_check.py \
    packaging/repository_check.py
.venv/bin/python packaging/release_check.py versions
```

No Windows troque `.venv/bin/` por `.venv\Scripts\`. Padrões de código, camadas e fluxo de contribuição em
[docs/development.md](docs/development.md) e [CONTRIBUTING.md](CONTRIBUTING.md).

## Estrutura do projeto

```text
.
├── src/atrox/
│   ├── domain/            entidades, objetos de valor, portas (Protocols) e regras puras
│   ├── application/       casos de uso, DTOs, sessão e configurações
│   ├── infrastructure/    SQLCipher, Argon2, scanner, processos, libvirt, logging, TOML
│   ├── presentation/
│   │   ├── cli/           Typer + Rich
│   │   └── gui/           PySide6 (Qt Widgets)
│   └── bootstrap/         composition root
├── tests/                 unit, integration, security
├── installer/             assistente de instalação e inicialização (stdlib pura)
├── packaging/             build de binários com PyInstaller e verificações de versão e repositório
├── CyberSec/              ferramentas oficiais por categoria (cada uma com versão e CHANGELOG próprios)
├── docs/                  arquitetura, modelo de ameaças, guias
├── .github/               CI, release por tag, Dependabot e regras de proteção para importar
├── run.sh                 ponto de entrada no Linux
├── run.ps1, run.cmd       ponto de entrada no Windows
└── pyproject.toml
```

## Remoção

```bash
./run.sh --uninstall
```

O inicializador lista exatamente o que será removido (`.venv/`, `build/`, `dist/`, `.atrox/` e o atalho, se
existir) e pede confirmação. Em seguida pergunta, separadamente, se os dados do usuário também devem ser apagados.
O padrão é preservar; a remoção dos dados exige digitar `REMOVER`. Depois disso basta apagar o diretório do
projeto. Detalhes em [docs/installation.md](docs/installation.md#remoção).

## Documentação

| Documento | Conteúdo |
| --- | --- |
| [docs/installation.md](docs/installation.md) | Instalação, binários, atalhos, remoção e solução de problemas |
| [docs/user-guide.md](docs/user-guide.md) | Uso do aplicativo e da CLI |
| [docs/tool-standard.md](docs/tool-standard.md) | Padrão de ferramentas: estrutura, manifesto, categorias, risco e requisitos do script |
| [docs/architecture.md](docs/architecture.md) | Camadas, regra de dependência, fluxos e modelo de threads |
| [docs/threat-model.md](docs/threat-model.md) | Ativos, atores, fronteiras de confiança, STRIDE e riscos residuais |
| [docs/development.md](docs/development.md) | Padrões de código, testes, migrações e extensões |
| [docs/releases.md](docs/releases.md) | Versionamento, CI, proteção da `main` e lançamento de versões |
| [SECURITY.md](SECURITY.md) | Política de segurança e divulgação responsável |
| [CHANGELOG.md](CHANGELOG.md) | Histórico de versões |

## Licença

Distribuído sob a licença MIT. Consulte [LICENSE](LICENSE).

Use o ATROX somente em sistemas e redes que você possui ou para os quais tem autorização formal e por escrito.

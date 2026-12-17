# Instalação

O ATROX é instalado e iniciado pelos scripts `run.sh` (Linux) e `run.cmd`/`run.ps1` (Windows). Eles apenas
localizam um Python adequado e delegam ao assistente em `installer/`, escrito somente com a biblioteca padrão.

## 1. Requisitos

| Item | Linux | Windows |
| --- | --- | --- |
| Sistema | x86_64; Arch Linux (prioridade), Debian, Ubuntu, Fedora e derivados | Windows 10 ou 11, x64 |
| Python | 3.11 ou superior com `venv` e `ensurepip` | 3.11 ou superior (python.org ou `winget`), com o Python Launcher `py` |
| Interface gráfica | Sessão X11 ou Wayland | Nativa |
| Rede | Necessária apenas para baixar dependências na instalação | Idem |
| Privilégios | Usuário comum. **Nunca** root | Usuário comum. **Nunca** "Executar como administrador" |

Instalando o Python:

```bash
sudo pacman -S --needed python
sudo apt install python3 python3-venv
sudo dnf install python3
```

```powershell
winget install Python.Python.3.13
```

Os comandos com `sudo` instalam pacotes do sistema e são separados do ATROX. O ATROX em si nunca roda elevado.

## 2. Primeira execução

```bash
./run.sh
```

```bat
run.cmd
```

O `run.sh`:

1. Recusa executar como root.
2. Procura `python3.14`, `python3.13`, `python3.12`, `python3.11` e `python3`, nessa ordem, e usa o primeiro com
   versão 3.11 ou superior. A variável `ATROX_PYTHON` permite indicar outro interpretador.
3. Verifica se os módulos `venv` e `ensurepip` existem (o segundo somente se `.venv` ainda não existir).
4. Entra no diretório do projeto e executa `python -m installer`, repassando os argumentos.

O `run.cmd` chama o `run.ps1` com `powershell.exe -NoProfile -ExecutionPolicy Bypass -File run.ps1`. O
`-ExecutionPolicy Bypass` vale somente para essa invocação do script e não altera a política de execução do
sistema nem do usuário. Quem preferir pode executar o `run.ps1` diretamente em um PowerShell cuja política
permita scripts locais. O `run.ps1` recusa sessões elevadas e procura `py -3.14` até `py -3.11`, `py -3`,
`python` e `python3`.

O assistente então:

| Etapa | Detalhe |
| --- | --- |
| Detecção | Sistema, distribuição (`/etc/os-release`), arquitetura, Python, interface gráfica (`DISPLAY` ou `WAYLAND_DISPLAY`) |
| Segurança | Recusa root e Administrador com código de saída 3 |
| Interface | `[1] Aplicativo desktop` ou `[2] CLI`. Sem interface gráfica no Linux, avisa e sugere a CLI |
| Formato | `[1] Executar a partir do código-fonte` (recomendado para desenvolvimento) ou `[2] Gerar binário standalone` |
| Resumo | Mostra interface, formato, ambiente virtual (criar ou reutilizar), pacote a instalar e caminho do binário |
| Instalação | Cria `.venv` (ou reutiliza um existente e válido), atualiza o `pip` na criação e executa `pip install --editable` com os extras necessários |
| Binário | Se escolhido, executa `packaging/build.py` dentro do `.venv` |
| Atalho | Para o aplicativo desktop, oferece atalho no menu. Padrão: não criar |
| Estado | Grava `.atrox/install.toml` (permissão `0600`, escrita atômica) |
| Início | Inicia o ATROX no modo escolhido |

Extras instalados conforme a escolha:

| Escolha | Comando executado no `.venv` |
| --- | --- |
| CLI, código-fonte | `pip install --editable .` |
| Aplicativo, código-fonte | `pip install --editable .[gui]` |
| CLI, binário | `pip install --editable .[build]` |
| Aplicativo, binário | `pip install --editable .[build,gui]` |

O `pip` sempre roda com `--require-virtualenv`, então nunca instala nada no Python do sistema.

## 3. Execuções seguintes

```bash
./run.sh
./run.sh doctor
./run.sh tools list
./run.sh -- --help
```

O inicializador lê `.atrox/install.toml` e inicia o ponto de entrada registrado sem perguntas. Os argumentos após
as opções do inicializador (ou após `--`) são repassados ao ATROX. O diretório de onde o `run.sh` foi chamado é
preservado como diretório de trabalho, então caminhos relativos funcionam.

| Opção | Efeito |
| --- | --- |
| `--reconfigure` | Ignora o estado salvo, refaz as perguntas e reinstala |
| `--mode gui\|cli` | Escolhe a interface. Se diferente da registrada, reinstala |
| `--format source\|binary` | Escolhe o formato. Se diferente do registrado, reinstala |
| `-y`, `--yes` | Não pergunta nada e usa os padrões (nunca apaga dados do usuário nem cria atalho) |
| `--no-launch` | Instala ou atualiza sem iniciar |
| `--status` | Mostra o sistema atual e a instalação registrada |
| `--uninstall` | Remove a instalação com confirmação |

Instalação não interativa, por exemplo em uma VM de testes:

```bash
./run.sh --mode cli --format source --yes --no-launch
```

Códigos de saída do inicializador: `0` sucesso, `1` falha, `2` argumentos inválidos, `3` execução elevada
recusada, `4` sistema não suportado, `5` instalação incompleta, `130` cancelado pelo usuário. Quando o ATROX é
iniciado, o código de saída é o do próprio ATROX.

## 4. Pontos de entrada

| Interface | Código-fonte (Linux) | Código-fonte (Windows) | Binário |
| --- | --- | --- | --- |
| Aplicativo | `.venv/bin/atrox-gui` | `.venv\Scripts\atrox-gui.exe` | `dist/atrox-gui/atrox-gui[.exe]` |
| CLI | `.venv/bin/atrox` | `.venv\Scripts\atrox.exe` | `dist/atrox[.exe]` |

Esses executáveis podem ser chamados diretamente, sem o `run.sh`.

## 5. Binários standalone

O build usa PyInstaller e é feito por `packaging/build.py`, executado com o Python do `.venv`:

```bash
.venv/bin/python -m pip install --editable ".[build,gui]"
.venv/bin/python packaging/build.py --target gui
.venv/bin/python packaging/build.py --target cli
```

| Alvo | Formato | Saída |
| --- | --- | --- |
| `gui` | Diretório autocontido, janela sem console | `dist/atrox-gui/atrox-gui` (Linux) ou `dist\atrox-gui\atrox-gui.exe` (Windows) |
| `cli` | Arquivo único, console | `dist/atrox` (Linux) ou `dist\atrox.exe` (Windows) |

Detalhes do build:

- Inclui os subpacotes de `atrox` necessários ao alvo, os dados do pacote (migrações, folhas de estilo, ícones), o
  SQLCipher (`sqlcipher3` com suas bibliotecas nativas) e o Argon2 (`argon2`, `_argon2_cffi_bindings`,
  `_cffi_backend`).
- O alvo `cli` exclui PySide6, então o binário da CLI não abre o aplicativo desktop (`atrox gui`). Use o binário
  `gui` para isso.
- Usa `--clean` e `--noconfirm`; arquivos intermediários ficam em `build/` e o `.spec` gerado em `build/spec/`.
  Nada disso é versionado.
- Não usa UPX: binários comprimidos dificultam a inspeção e costumam gerar falsos positivos em antivírus.
- Ícone: no Windows, coloque `packaging/icons/atrox.ico` para que seja aplicado ao executável. Sem o arquivo, o
  build segue sem ícone. No Linux o ícone vem do atalho `.desktop`.

### Sem compilação cruzada

PyInstaller empacota o interpretador e as bibliotecas nativas do sistema em que roda. Gere o binário do Linux no
Linux e o do Windows no Windows, na mesma arquitetura de destino. Para máxima compatibilidade no Linux, gere em
uma distribuição com glibc igual ou mais antiga que a das máquinas de destino.

### Builds reprodutíveis

Para builds comparáveis entre execuções:

- Use um ambiente limpo e dedicado (VM ou container de build), com as mesmas versões de Python e dependências.
- Instale a partir de um ambiente virtual novo e registre as versões com `pip freeze`.
- O `build.py` fixa `PYTHONHASHSEED=0` para o PyInstaller. Defina também `SOURCE_DATE_EPOCH` se precisar de
  datas estáveis nos metadados.
- Publique o SHA-256 dos artefatos junto com o `pip freeze` usado:

```bash
sha256sum dist/atrox dist/atrox-gui/atrox-gui
```

```powershell
Get-FileHash dist\atrox.exe -Algorithm SHA256
```

Os binários não são assinados digitalmente nesta versão. No Windows, o SmartScreen pode exibir aviso na primeira
execução.

## 6. Atalho no menu

Oferecido apenas para o aplicativo desktop e somente criado com resposta explícita.

| Sistema | Arquivo | Conteúdo |
| --- | --- | --- |
| Linux | `~/.local/share/applications/atrox.desktop` (respeita `XDG_DATA_HOME`) | Entrada `.desktop` apontando para o binário ou para `.venv/bin/atrox-gui`, com ícone do projeto |
| Windows | `%APPDATA%\Microsoft\Windows\Start Menu\Programs\ATROX\ATROX.cmd` | Lançador `.cmd` que inicia `atrox-gui.exe` |

O caminho é registrado em `.atrox/install.toml` e removido pelo `--uninstall`. No Windows, um `.cmd` é usado em
vez de um `.lnk` porque criar atalhos `.lnk` exige COM; o menu Iniciar pode levar alguns instantes para indexá-lo.

## 7. Remoção

```bash
./run.sh --uninstall
```

1. O inicializador descobre os diretórios de dados do usuário (consultando o próprio ATROX no `.venv`, ou pelas
   regras padrão do sistema e de `ATROX_HOME`).
2. Lista os artefatos de instalação existentes: `.venv/`, `build/`, `dist/`, `.atrox/` e o atalho do menu.
3. Pergunta se devem ser removidos. Padrão: não.
4. Lista, separadamente, os diretórios de dados do usuário (banco criptografado, cofre, configurações, logs,
   relatórios, exportações e backups) e pergunta se também devem ser apagados. Padrão: não. Para confirmar é
   preciso digitar `REMOVER`. Em modo `--yes` os dados nunca são apagados.
5. Caminhos amplos demais (raiz do sistema, diretório pessoal ou seus ancestrais) nunca são apagados
   automaticamente.

Depois disso, apague o diretório do projeto para concluir a remoção. Remoção manual equivalente:

```bash
rm -rf .venv build dist .atrox ~/.local/share/applications/atrox.desktop
rm -rf ~/.config/atrox ~/.local/share/atrox
```

A segunda linha apaga os dados definitivamente. Faça um backup antes, se necessário.

## 8. Solução de problemas

### Python não encontrado ou antigo

`run.sh` informa `Python 3.11 ou superior não encontrado no PATH`. Instale pelo gerenciador de pacotes (seção 1)
ou aponte um interpretador específico:

```bash
ATROX_PYTHON=/opt/python3.12/bin/python3.12 ./run.sh
```

No Windows, confira `py --list`. Se `python` abrir a Microsoft Store, desative os "aliases de execução de
aplicativo" de `python.exe` em Configurações, Aplicativos, Configurações avançadas de aplicativos.

### PowerShell recusa o script

Se uma política de grupo (GPO) definir `ExecutionPolicy` em nível de máquina, o `-ExecutionPolicy Bypass` do
`run.cmd` é ignorado e o `run.ps1` não roda. Nesse caso peça ao administrador uma exceção para scripts locais ou
execute o assistente diretamente com `py -3 -m installer` a partir do diretório do projeto.

### Módulo venv ausente

Em Debian e Ubuntu o `venv` e o `ensurepip` vêm em pacote separado:

```bash
sudo apt install python3-venv
```

Em versões específicas pode ser necessário `python3.12-venv`, por exemplo.

### Ambiente virtual existente inválido

Se `.venv` existe mas não é um ambiente Python 3.11+ válido, o inicializador não o sobrescreve. Remova-o
(`rm -rf .venv` ou `./run.sh --uninstall`) e execute novamente.

### Estado de instalação inválido

Mensagem `Arquivo de instalação inválido` ou `Não foi possível ler .atrox/install.toml`: execute
`./run.sh --reconfigure`.

### Executável do ATROX não encontrado

O estado aponta para um executável que não existe mais (por exemplo, `dist/` foi apagado). Execute
`./run.sh --reconfigure`.

### Aplicativo desktop não abre no Linux

Mensagens como `could not load the Qt platform plugin "xcb"` ou `"wayland"` indicam bibliotecas de sistema
ausentes ou sessão sem display.

- Confirme que existe sessão gráfica: `echo $DISPLAY $WAYLAND_DISPLAY`. Via SSH sem encaminhamento X, use a CLI.
- Arch Linux: `sudo pacman -S --needed libxkbcommon-x11 xcb-util-cursor xcb-util-wm xcb-util-keysyms
  xcb-util-image xcb-util-renderutil qt6-wayland`.
- Debian e Ubuntu: `sudo apt install libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-keysyms1
  libxcb-image0 libxcb-render-util0 libegl1`.
- Fedora: `sudo dnf install xcb-util-cursor libxkbcommon-x11 xcb-util-wm xcb-util-keysyms xcb-util-image
  xcb-util-renderutil`.
- Para forçar a plataforma: `QT_QPA_PLATFORM=wayland ./run.sh` ou `QT_QPA_PLATFORM=xcb ./run.sh`.
- Diagnóstico detalhado: `QT_DEBUG_PLUGINS=1 ./run.sh`.

### SQLCipher indisponível

`atrox doctor` mostra "sem criptografia" ou o login falha com erro de banco indisponível.

- O pacote `sqlcipher3-wheels` publica wheels para Linux x86_64 e Windows amd64. Em outras arquiteturas pode não
  haver wheel pronta.
- Reinstale as dependências: `./run.sh --reconfigure` ou
  `.venv/bin/python -m pip install --force-reinstall sqlcipher3-wheels`.
- Teste: `.venv/bin/python -c "import sqlcipher3; print(sqlcipher3.sqlite_version)"`.
- Um banco criado com SQLCipher nunca é aberto sem criptografia. Se o módulo sumiu depois da criação, o login
  falha até o módulo voltar. Um banco criado sem SQLCipher continua sem criptografia; para migrar, faça
  exportação do catálogo, crie um novo diretório de dados com SQLCipher disponível e cadastre novamente.

### Laboratórios indisponíveis

`atrox labs status` reporta libvirt ausente: instale `qemu`/`libvirt` (`sudo pacman -S --needed qemu-full libvirt`),
habilite `libvirtd` e adicione seu usuário ao grupo `libvirt`. No Windows a integração não é suportada.

### Antivírus no Windows bloqueando o binário

Binários PyInstaller sem assinatura podem ser marcados por heurística. Gere o binário localmente a partir do
código, confira o SHA-256 e, se necessário, use o formato código-fonte.

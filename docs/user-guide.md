# Guia do usuário

Este guia cobre o uso diário do ATROX pelo aplicativo desktop e pela CLI. Para instalar, consulte
[installation.md](installation.md). Os nomes de comandos da CLI refletem a versão 0.1 e podem mudar; use
`atrox --help` para a referência exata da sua versão.

## 1. Primeiro acesso

Na primeira abertura o ATROX pede a criação da senha de acesso.

- Mínimo de 12 caracteres e pelo menos três tipos (minúsculas, maiúsculas, dígitos, símbolos), ou uma frase-senha
  com 20 caracteres ou mais. Senhas comuns e com pouca variedade são recusadas.
- A senha é confirmada duas vezes. Não existe senha padrão.
- O ATROX cria os diretórios de dados com permissões restritas, o cofre `vault.json` e o banco criptografado.
- **Não há recuperação de senha.** Sem ela, o banco e os backups criptografados não podem ser lidos. Guarde a senha
  em um gerenciador de senhas.

CLI:

```bash
atrox init
atrox doctor
```

`atrox doctor` confirma se o banco está criptografado com SQLCipher, se as permissões estão corretas e quais
módulos opcionais (virtualização, interface gráfica) estão disponíveis.

## 2. Login e bloqueio

- Mensagens de erro de login são genéricas de propósito.
- Após 5 tentativas erradas, novas tentativas ficam bloqueadas por 30 segundos; o tempo dobra a cada falha até
  15 minutos. O bloqueio nunca é permanente.
- Bloqueio manual: botão de bloqueio na barra superior do aplicativo. O banco é fechado e a chave é apagada da
  memória; a tela bloqueada não mostra dados.
- Bloqueio por inatividade: configurável em Configurações, Segurança (padrão de 10 minutos; 0 desativa).
- Na CLI interativa (`atrox` sem argumentos) a autenticação vale para a sessão do processo. No modo comando, cada
  invocação autentica de novo.

## 3. Diretórios e varredura

Escolha uma pasta raiz de ferramentas separada do código do ATROX, por exemplo:

```text
~/CyberSec/
├── Exploitation/
├── Malware/
├── Pentest/
├── Recon/
├── Forensics/
└── Scripts/
```

O primeiro nível abaixo da raiz é a categoria, a menos que o manifesto declare uma categoria válida. Não aninhe
categorias e não monitore a própria pasta de categoria. O padrão completo está em
[tool-standard.md](tool-standard.md).

```bash
atrox dirs add ~/CyberSec
atrox dirs list
atrox scan
```

O que o scanner faz:

- Lê a árvore recursivamente, sem seguir links simbólicos (configurável) e detectando ciclos.
- Ignora `.git`, `node_modules`, `.venv`, `venv`, `__pycache__`, caches, `target`, `dist`, `build` e outros nomes
  configuráveis.
- Reconhece projetos (diretório com `atrox-tool.toml`, `pyproject.toml`, `package.json`, `Cargo.toml`, `go.mod`,
  `Makefile` ou um ponto de entrada conhecido) como uma única ferramenta.
- Estima a linguagem pela extensão e pelo cabeçalho. A estimativa não prova a linguagem nem a segurança.
- Calcula o SHA-256 do arquivo de entrada, até o limite configurado.
- Estima o risco pela categoria e pelo tipo (binários são no mínimo risco alto).
- Atualiza o catálogo sem duplicar. Se o hash mudou, o perfil de execução é revogado.

O que o scanner nunca faz: executar, importar, alterar, instalar dependências ou baixar conteúdo.

No aplicativo a varredura mostra progresso, arquivos ignorados e erros, e pode ser pausada ou cancelada.

## 4. Catálogo

```bash
atrox tools list --category recon --language python
atrox tools show 12
atrox tools edit 12 --description "Enumeração de subdomínios do laboratório"
atrox tools fav 12
```

Cada ferramenta mostra nome, descrição, categoria, linguagem, caminho, arquivo de entrada, hash, última
verificação, risco estimado, perfil associado, tags, favorito e observações. Remover uma ferramenta do catálogo
nunca apaga arquivos do disco.

### Página da ferramenta

No aplicativo, um duplo clique na ferramenta (ou o botão **Abrir página**) abre a página dedicada; **Voltar ao
catálogo** retorna à lista. Na CLI, `atrox tools show <id>` mostra o mesmo conteúdo. A página reúne:

- identificador do manifesto, estado e risco;
- integridade, verificada na hora: o SHA-256 atual do arquivo de entrada é comparado com o hash fixado na
  aprovação;
- perfil com a data de aprovação, ou o perfil sugerido com **Revisar e aprovar**;
- parâmetros: no aplicativo, os valores preenchidos seguem para a revisão do plano por **Revisar plano e
  executar**; na CLI, o próximo passo já traz o comando `atrox run` com os parâmetros obrigatórios;
- resultado estruturado da última execução, quando a ferramenta declara `[output]`;
- última execução (status, código de saída, duração, log) e as últimas 20 linhas da saída registrada, com
  sequências de terminal removidas e segredos mascarados;
- o próximo passo recomendado para o estado atual.

| Estado | Significado | Próximo passo |
| --- | --- | --- |
| Revisada | Perfil aprovado e hash do arquivo de entrada confere | Revisar o plano e executar |
| Revisão pendente | Nenhum perfil aprovado | Revisar o código e aprovar o perfil |
| Alterada desde a revisão | O arquivo de entrada mudou depois da aprovação | Revisar as mudanças, reindexar e aprovar de novo |
| Indisponível | Arquivo de entrada ausente, não definido ou ilegível | Corrigir o arquivo de entrada e reindexar |
| Requer ATROX mais recente | `minimum_atrox_version` acima da versão instalada | Atualizar o ATROX |
| Desativada | Ferramenta desativada no catálogo | Ativar em Editar metadados |

O estado é um resumo: o plano de execução continua sendo a verificação definitiva e pode trazer outros bloqueios
(por exemplo, risco crítico no host). A data de aprovação é apagada sempre que o perfil é revogado: arquivo de
entrada trocado, conteúdo alterado detectado na varredura ou perfil removido.

### Nova ferramenta no padrão

```bash
atrox new-tool forensics hash_identifier --description "Calcula hashes e verifica a integridade de arquivos"
atrox scan
```

`atrox new-tool <categoria> <nome>` cria a pasta da ferramenta dentro do diretório monitorado, já com manifesto,
`main.py`, README, CHANGELOG, `pyproject.toml` e testes. Nada é executado nem instalado, e nenhuma pasta existente é
sobrescrita. Com mais de um diretório monitorado, informe a raiz com `--root`. O comando mostra os próximos passos:
implementar, validar, catalogar com `atrox scan`, revisar e aprovar. Regras completas na seção 8.1 de
[tool-standard.md](tool-standard.md).

### Manifesto opcional `atrox-tool.toml`

Coloque o arquivo na raiz da ferramenta para descrever seus metadados:

```toml
[tool]
id = "pentest.exemplo"
name = "Exemplo de ferramenta"
description = "Ferramenta de laboratório para testes autorizados"
version = "1.0.0"
category = "pentest"
language = "python"
entrypoint = "main.py"
tags = ["web", "lab", "auditoria"]

[execution]
profile = "host-safe"

[compatibility]
minimum_atrox_version = "0.1.0"
```

O manifesto é apenas declarativo. Ele nunca autoriza execução nem associa perfil automaticamente:

- `execution.profile` aparece nos detalhes como **perfil sugerido, não aprovado**. Para aprová-lo, revise o código
  e use `atrox tools approve <id>` ou o botão **Revisar e aprovar** na tela de ferramentas. A aprovação pede
  confirmação e fixa o hash do arquivo de entrada, exatamente como `atrox tools profile`.
- `tool.id` é a identidade estável da ferramenta. Se outro item do catálogo já usa o mesmo identificador, a
  varredura avisa e não o reatribui.
- `compatibility.minimum_atrox_version` acima da versão instalada bloqueia a execução com mensagem clara.
- `requires_confirmation = false` é ignorado com aviso, porque a confirmação é sempre obrigatória.

A varredura mostra **avisos do manifesto** (na CLI, ao final do relatório; no aplicativo, na aba "Avisos do
manifesto"): seções e campos desconhecidos, como `[atrox]` ou `execution_profile`, categoria interpretada por
sinônimo, identificador inválido ou duplicado, perfil inexistente, versão mínima inválida ou acima da instalada e
perfil de host sugerido para ferramenta de risco crítico. Campos, limites, categorias, sinônimos, regras de risco e
extensões planejadas estão em [tool-standard.md](tool-standard.md).

## 5. Perfis de execução

| Perfil | Isolamento | Situação |
| --- | --- | --- |
| `inspect-only` | Nenhum, somente metadados | Sem execução |
| `host-safe` | Host com ambiente mínimo, timeout de 300 s e limite de saída de 1 MiB | Disponível |
| `lab-container` | Container com restrições | Em desenvolvimento, bloqueado |
| `vm-lab` | Execução dentro de VM de laboratório | Em desenvolvimento, bloqueado |
| `malware-analysis-vm` | VM descartável, rede desativada | Em desenvolvimento, bloqueado |

O perfil `host-safe` permite apenas interpretadores conhecidos (`python3`, `bash`, `sh`, `pwsh`, `node`, `ruby`,
`java` e equivalentes). Binários nativos exigem um perfil que os permita explicitamente. Ferramentas de risco
crítico nunca rodam no host.

```bash
atrox profiles list
atrox tools profile 12 host-safe
atrox tools approve 12
atrox tools profile 12 none
```

`atrox tools approve` aplica o perfil sugerido pelo manifesto depois da sua confirmação.

## 6. Revisão e execução

Antes de qualquer execução o ATROX monta e exibe o plano:

- ferramenta, executável resolvido e argumentos (segredos aparentes são mascarados na exibição);
- diretório de trabalho e pastas acessíveis;
- perfil, isolamento e política de rede;
- timeout e limite de saída;
- risco estimado, avisos e bloqueios.

Se houver qualquer bloqueio (sem perfil, hash alterado, interpretador não permitido, processo elevado, perfil
isolado ainda não disponível, risco crítico no host, argumentos ou parâmetros inválidos, versão mínima do ATROX
acima da instalada), o botão de executar fica desabilitado
e a CLI recusa. Com o plano limpo, a execução exige confirmação explícita, e o plano é recalculado no momento de
iniciar.

```bash
atrox run 12 -- --target 10.0.0.5 --ports 1-1024
atrox run 15 --param file=/home/user/lab/amostra.bin --param algorithm=md5
```

### Parâmetros tipados

Quando o manifesto declara `[[parameters]]`, a revisão de execução do aplicativo mostra um formulário: seletor
de arquivo ou diretório, lista de opções, campo numérico, caixa de seleção para flags e campo de texto. Campos
obrigatórios têm `*`. Na CLI, informe cada valor com `--param nome=valor` (os nomes estão em `atrox tools show`).

O ATROX valida cada valor antes do plano: tipo, opções permitidas, limites numéricos e existência do arquivo ou
diretório (caminho absoluto). Cada valor vira um único argumento `--flag=valor`, sem shell. Argumentos livres
continuam disponíveis em "Argumentos adicionais" ou após `--`, e são passados depois dos parâmetros. Alterar
qualquer parâmetro depois de revisar o plano exige revisar de novo. Regras completas em
[tool-standard.md](tool-standard.md), seção 4.1.

### Resultado estruturado

Ferramentas que declaram `[output] format = "json"` devolvem campos, por exemplo `SHA-256` e `Comparação`. O plano
mostra a linha "Resultado estruturado" e, ao final, a sessão de execução, `atrox run` e a página da ferramenta
exibem a seção "Resultado (produzido pela ferramenta)". Os campos são sempre texto, com sequências de terminal
removidas e segredos mascarados, e ficam no histórico criptografado. Resultado ausente, inválido, acima de 64 KiB
ou com o arquivo trocado por link é descartado, e o motivo aparece no lugar dos campos. A integridade do arquivo
da ferramenta é outra coisa e continua na linha "Integridade" da página. Regras completas em
[tool-standard.md](tool-standard.md), seção 4.2.

### Console de processos

O console mostra stdout e stderr separados, em tempo real, com indicação persistente do ambiente (Host). Ele
permite interromper o processo (a árvore de processos inteira é encerrada), limpar a tela, copiar e exportar a
saída. **O console não é um terminal isolado:** comandos de perfis `host-safe` rodam no host com os privilégios
do seu usuário. Um terminal interativo completo (PTY) está em desenvolvimento.

### Histórico e auditoria

```bash
atrox history
atrox audit
```

O histórico guarda início, fim, status, código de saída, perfil e caminho do log da execução. A saída completa
fica no arquivo de log, nunca no banco. A auditoria registra login, falhas, bloqueios, configurações, diretórios,
perfis, execuções, VMs, snapshots, backups e relatórios.

## 7. Laboratórios e avaliação de isolamento

Disponível no Linux com QEMU/KVM e libvirt (`virsh` no `PATH`). O ATROX administra VMs existentes; ele não cria
nem modifica a configuração de VMs.

```bash
atrox labs status
atrox labs machines
atrox labs networks
atrox labs add
atrox labs list
atrox labs assess <laboratório>
atrox labs snapshots <laboratório>
atrox labs start <laboratório>
atrox labs revert <laboratório> <snapshot>
```

A avaliação de isolamento verifica a configuração declarada da VM:

| Achado | Laboratório comum | Laboratório de malware |
| --- | --- | --- |
| Interface em bridge ou direct | Crítico | Crítico |
| NAT ou rede de usuário com saída externa | Aviso | Crítico |
| Pastas compartilhadas, clipboard, USB | Aviso | Crítico |
| Rede isolada presente | Nenhum | Informativo (recomenda desativar) |

Uma VM de análise de malware com achado crítico não é iniciada pelo ATROX. Iniciar, desligar e reverter snapshot
exigem confirmação. A avaliação não garante isolamento absoluto: ela não detecta vulnerabilidades do hipervisor.

Boas práticas: VM dedicada e descartável, snapshot limpo antes de cada análise, reversão ao final, rede
desativada, sem compartilhamentos e imagens separadas das amostras.

## 8. Relatórios

```bash
atrox reports list
atrox reports show 3
atrox reports export 3 ~/Relatorios/relatorio-3.md
```

Relatórios são arquivos Markdown no diretório de dados, associáveis a ferramentas e execuções, com data, ambiente
e escopo. O banco guarda apenas a referência e o hash. Exportação em PDF está em desenvolvimento.

## 9. Backup e restauração

```bash
atrox backup create
atrox backup verify ~/.local/share/atrox/backups/atrox-20261217-153000.db
atrox backup restore ~/.local/share/atrox/backups/atrox-20261217-153000.db
atrox backup export-catalog
```

- O backup usa a API de backup do SQLite e é criptografado com a mesma chave do banco quando há SQLCipher.
- Todo backup é verificado após a criação.
- A restauração verifica o arquivo, pede confirmação, guarda o banco atual como `*.pre-restore` e valida a
  integridade depois de substituir.
- Um backup criado com outra senha não é aceito. Após `atrox passwd`, backups antigos continuam cifrados com a
  senha anterior: crie um backup novo logo depois de trocar a senha.
- A exportação do catálogo gera um arquivo sem segredos, útil para inventário.

Guarde backups com o mesmo cuidado do banco e, de preferência, fora da máquina.

## 10. Configurações

| Aba | Itens |
| --- | --- |
| Geral | Tema, idioma, comportamento ao fechar |
| Diretórios | Diretórios monitorados, nomes ignorados, profundidade, limite de hash, links simbólicos, intervalo de reindexação |
| Segurança | Alterar senha, bloqueio por inatividade, tentativas livres, tempos de bloqueio, histórico do console, estado da criptografia |
| Execução | Perfil padrão, timeout padrão, limite de saída |
| Virtualização | URI de conexão libvirt (`qemu:///system` por padrão), laboratório padrão |
| Logs | Nível, tamanho máximo e quantidade de arquivos rotacionados |
| Backup | Backup automático e quantidade de backups mantidos |

As configurações não secretas ficam em `config.toml` no diretório de configuração. Alterações são auditadas.

```bash
atrox config show
atrox config set
```

## 11. Política de bloqueio, em resumo

| Tentativas erradas consecutivas | Espera antes da próxima tentativa |
| --- | --- |
| 1 a 4 | Nenhuma |
| 5 | 30 s |
| 6 | 60 s |
| 7 | 120 s |
| 8 | 240 s |
| 9 | 480 s |
| 10 ou mais | 900 s (teto) |

Os valores podem ser ajustados em Configurações, Segurança, dentro de limites seguros (teto máximo de 24 horas).
Um login correto zera o contador.

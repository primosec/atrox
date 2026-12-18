# Modelo de ameaças

Este documento descreve os ativos protegidos pelo ATROX, os atores considerados, as fronteiras de confiança, a
análise STRIDE, as mitigações implementadas (com os módulos responsáveis) e os riscos residuais aceitos.

Escopo: ATROX 0.1.x, aplicativo de usuário único executado localmente em Linux ou Windows.

## 1. Ativos

| ID | Ativo | Onde fica | Por que importa |
| --- | --- | --- | --- |
| A1 | Senha de acesso | Somente na memória durante a digitação e a derivação | Protege o uso da interface e deriva a chave do banco |
| A2 | Chave do banco | Memória (`bytearray`), nunca em disco | Dá acesso a todo o catálogo e histórico |
| A3 | Banco `atrox.db` | Diretório de dados | Catálogo, perfis, histórico, laboratórios, auditoria, índice de relatórios |
| A4 | Cofre `vault.json` | Diretório de dados | Hash da senha, salts, parâmetros da KDF, estado de bloqueio |
| A5 | Backups | `backups/` | Cópia integral do banco |
| A6 | Logs de execução, relatórios, exportações e resultados em trânsito | `logs/`, `reports/`, `exports/`, `results/` | Saída de ferramentas, achados de testes, metadados de alvos |
| A7 | Integridade das ferramentas catalogadas | Diretórios do usuário | Garante que o que roda é o que foi revisado |
| A8 | Integridade do host | Sistema do usuário | Não pode ser afetado por ferramentas ou amostras |
| A9 | Isolamento dos laboratórios | Configuração libvirt | Impede que amostras alcancem a rede ou o host |

## 2. Atores

| Ator | Capacidade | Considerado |
| --- | --- | --- |
| Usuário legítimo | Conhece a senha, opera o ATROX | Sim, inclusive erros operacionais |
| Pessoa com acesso físico ou ao disco desligado | Copia arquivos, backups, disco | Sim |
| Outro usuário local sem privilégios | Lê arquivos com permissões abertas | Sim |
| Pessoa com a sessão desbloqueada momentaneamente | Usa a interface aberta | Sim (bloqueio manual e por inatividade) |
| Ferramenta ou script catalogado malicioso ou adulterado | Código arbitrário se executado | Sim |
| Amostra de malware | Código hostil, tenta escapar e se propagar | Sim, somente dentro de VM |
| Root, Administrador ou malware já presente na conta do usuário | Controle total do processo e da memória | Não mitigável (ver riscos residuais) |
| Atacante remoto | Sem superfície de rede própria do ATROX | Indireto: dependências e ferramentas de terceiros |

## 3. Fronteiras de confiança

```text
+---------------------------------------------------------------------------------+
| Host do usuário                                                                 |
|                                                                                 |
|  +------------------------+   B1    +--------------------------------------+    |
|  | Usuário (teclado/tela) | <-----> | Processo ATROX (CLI ou GUI)          |    |
|  +------------------------+         |   domain / application / infra       |    |
|                                     +---+-----------+-----------+----------+    |
|                                         | B2        | B3        | B4            |
|                                         v           v           v               |
|                        +----------------+--+ +------+------+ +--+------------+  |
|                        | Dados do ATROX    | | Diretórios  | | Processos     |  |
|                        | banco, cofre,     | | de          | | filhos        |  |
|                        | logs, backups     | | ferramentas | | (host-safe)   |  |
|                        +-------------------+ +-------------+ +---------------+  |
|                                                     B5 |                        |
|                                                        v                        |
|                                       +----------------+-------------------+    |
|                                       | libvirt / virsh  ->  VM de         |    |
|                                       | laboratório (B6: hipervisor)       |    |
|                                       +------------------------------------+    |
+---------------------------------------------------------------------------------+
```

| Fronteira | Descrição |
| --- | --- |
| B1 | Entrada do usuário: senha, caminhos, argumentos, confirmações |
| B2 | Persistência: arquivos que podem ser copiados ou lidos fora do ATROX |
| B3 | Conteúdo não confiável: arquivos e manifestos descobertos pelo scanner |
| B4 | Execução: processo filho com os privilégios do usuário |
| B5 | Controle do hipervisor via `virsh` e XML de domínio |
| B6 | Isolamento da VM, garantido pelo hipervisor e pela configuração |

## 4. Análise STRIDE

| Categoria | Ameaça | Mitigação | Módulos |
| --- | --- | --- | --- |
| Spoofing | Adivinhar a senha pela interface | Argon2id, política de senha, bloqueio progressivo (5 tentativas livres, 30 s dobrando até 15 min), mensagens de erro genéricas | `domain/services/password_policy.py`, `domain/services/lockout_policy.py`, `application/services/auth_service.py` |
| Spoofing | Usar a sessão aberta de outra pessoa | Bloqueio manual e por inatividade, senha exigida para desbloquear, tela bloqueada sem dados sensíveis | `application/services/auth_service.py`, `presentation/gui` |
| Tampering | Trocar o arquivo de uma ferramenta já revisada | SHA-256 do arquivo de entrada conferido no plano e na execução; divergência revoga o perfil | `application/services/scan_service.py`, `application/services/execution_service.py`, `infrastructure/filesystem/hasher.py` |
| Tampering | Manifesto `atrox-tool.toml` tentar autorizar execução | Manifesto é só metadado; nunca associa perfil automaticamente | `infrastructure/filesystem/manifest_reader.py`, `application/services/scan_service.py` |
| Tampering | Symlink ou caminho apontando para fora da raiz | Symlinks não seguidos por padrão, detecção de ciclos, `ensure_within` antes de executar | `infrastructure/filesystem/directory_walk.py`, `domain/services/path_guard.py` |
| Tampering | Ferramenta trocar o arquivo de resultado por link, pipe ou arquivo gigante para ler dados de fora ou travar o ATROX | Arquivo criado exclusivo (`0600`) em pasta `0700`; leitura sem seguir link (`O_NOFOLLOW`), sem bloquear (`O_NONBLOCK`), só arquivo regular com o mesmo inode, no máximo 64 KiB; arquivo apagado após a leitura; caminho fora da pasta nunca é lido nem apagado | `infrastructure/filesystem/result_store.py`, `infrastructure/filesystem/safe_file.py` |
| Tampering | Resultado JSON malicioso (aninhamento profundo, números enormes, markup, sequências de terminal) | Parser trata recursão e números inválidos como resultado inválido; limites de campos e tamanho; remoção de controles antes da redação; exibição só como texto | `domain/services/result_parser.py`, `domain/services/text_sanitizer.py` |
| Tampering | `atrox new-tool` gravar fora da raiz ou sobrescrever uma ferramenta existente | Nome de pasta validado por expressão restrita (sem `/`, `..` ou acento); pasta de categoria que seja link simbólico ou arquivo é recusada; pasta de ferramenta criada com `mkdir` exclusivo e arquivos com `O_EXCL` e `O_NOFOLLOW`; nome repetido em qualquer categoria ou `tool.id` já catalogado é recusado; falha no meio remove somente o que foi criado | `domain/entities/blueprint.py`, `infrastructure/filesystem/scaffold_writer.py`, `application/services/tool_scaffold_service.py` |
| Tampering | Nome ou descrição informados em `atrox new-tool` injetarem código no `main.py` ou no manifesto, ou esconderem conteúdo (Trojan Source) | Nome exibido limitado a letras, dígitos, espaço e pontuação simples, sem aspas nem barra invertida; caracteres de controle, quebras de linha e caracteres invisíveis (formatação Unicode, largura zero, inversão de direção) recusados; strings TOML escapadas; a descrição nunca entra no código Python; perfil sugerido nunca é de host para risco crítico | `domain/entities/blueprint.py`, `application/scaffold/renderer.py`, `domain/services/scaffold_rules.py` |
| Tampering | Injeção de comandos por argumentos | Lista de argumentos, `shell=False`, limite de quantidade e tamanho, rejeição de byte nulo | `application/services/execution_service.py`, `infrastructure/process/subprocess_runner.py` |
| Tampering | Banco adulterado ou corrompido | SQLCipher (autenticação de páginas), verificação de integridade em backup e restauração, cópia `*.pre-restore` | `infrastructure/persistence` |
| Tampering | Restaurar backup de outra senha ou corrompido | Verificação antes de substituir; confirmação explícita obrigatória | `application/services/backup_service.py` |
| Repudiation | Negar uma execução ou alteração | Trilha de auditoria no banco para login, bloqueio, configuração, diretórios, perfis, execuções, VMs, snapshots, backups e relatórios | `application/services/audit_service.py`, `domain/value_objects/audit.py` |
| Information disclosure | Cópia do disco ou do backup | Banco e backups criptografados com chave derivada da senha; arquivos `0600` e diretórios `0700` | `infrastructure/security`, `infrastructure/persistence`, `infrastructure/platform` |
| Information disclosure | Segredos em logs e histórico | `SecretRedactor` em auditoria, logs técnicos e argumentos exibidos; histórico guarda resumo, não saída integral | `domain/services/secret_redactor.py`, `infrastructure/logging` |
| Information disclosure | Variáveis de ambiente sensíveis herdadas pela ferramenta | Ambiente mínimo construído do zero | `infrastructure/process/environment.py` |
| Information disclosure | Exportação do catálogo com dados sensíveis | Exportação sem segredos, somente metadados | `application/services/backup_service.py` |
| Denial of service | Saída gigante ou processo infinito | Timeout por perfil, limite de saída, cancelamento que encerra a árvore de processos | `infrastructure/process` |
| Denial of service | Varredura de árvore enorme ou cíclica | Profundidade máxima, limite de bytes para hash, detecção de ciclos, pausa e cancelamento | `infrastructure/filesystem`, `application/settings.py` |
| Denial of service | Terceiro provocar bloqueio permanente | Bloqueio sempre temporário, com teto configurável de no máximo 24 h | `domain/services/lockout_policy.py` |
| Elevation of privilege | Rodar o ATROX como root ou Administrador | Executor bloqueia execuções em processo elevado; instalador e scripts `run` recusam elevação | `application/services/execution_service.py`, `infrastructure/platform/privileges.py`, `installer/platform_probe.py`, `run.sh`, `run.ps1` |
| Elevation of privilege | Executar malware ou ferramenta crítica no host | Risco crítico nunca roda no host; perfis de VM e container bloqueados até a integração real | `application/services/execution_service.py`, `domain/services/defaults.py` |
| Elevation of privilege | VM de malware com rede ou compartilhamentos | `IsolationPolicy` classifica bridge, direct, NAT, user, pastas, clipboard e USB; achado crítico impede iniciar a VM de malware | `domain/services/isolation_policy.py`, `application/services/lab_service.py` |
| Elevation of privilege | XML malicioso do hipervisor | Parser seguro sem entidades externas; `virsh` com lista de argumentos e timeout | `infrastructure/virtualization` |

## 5. Mitigações transversais

- Nenhum uso de `shell=True`, `os.system`, `eval`, `exec` ou `pickle` com dados externos.
- Todas as datas em UTC; auditoria com data confiável do relógio do sistema.
- Erros esperados apresentados sem stack trace; detalhes técnicos somente no log privado.
- Instalação: `pip` executado apenas dentro do ambiente virtual (`--require-virtualenv`), argumentos sempre em
  lista, estado de instalação gravado de forma atômica com permissão `0600`.
- Binários gerados sem UPX e com `PYTHONHASHSEED` fixo, para facilitar inspeção e reprodutibilidade.

## 6. Riscos residuais

| Risco | Motivo | Recomendação |
| --- | --- | --- |
| Root, Administrador ou malware na conta do usuário | Controle total da memória e do processo | Host atualizado, criptografia de disco, conta dedicada |
| Senha fraca | A força da criptografia depende da senha | Frase-senha longa; a política rejeita senhas fracas |
| Banco sem SQLCipher | Módulo indisponível no momento da criação | Verificar `atrox doctor`; reinstalar dependências antes do primeiro acesso |
| Logs, relatórios e exportações sem criptografia própria | Arquivos ficam fora do banco | Criptografia de disco completo |
| `host-safe` não é sandbox | Processo roda com os privilégios do usuário, com rede | Usar somente para ferramentas revisadas; o resto em VM |
| Vulnerabilidade no hipervisor | Fora do controle do ATROX | Manter QEMU, libvirt e kernel atualizados; snapshots e rede desativada |
| Resíduos de segredo na memória | Limitação do Python | Encerrar o ATROX após o uso; bloquear a sessão ao se ausentar |
| Dependências de terceiros | Cadeia de suprimentos do PyPI | Versões mínimas fixadas, revisão de atualizações, build em ambiente limpo |
| Atalho `.cmd` no Windows | Arquivo de texto editável pelo próprio usuário | Atalho opcional, criado só com confirmação |

## 7. Revisão

Este modelo deve ser revisto a cada nova funcionalidade que cruze uma fronteira de confiança, em especial a
execução isolada em container ou VM, o terminal interativo e o catálogo de amostras.

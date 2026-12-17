# Changelog

Todas as mudanças relevantes do ATROX são registradas neste arquivo.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o projeto adota
[Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Não lançado]

### Adicionado

- Versão 0.1.0 em preparação, primeira versão alfa.
- Arquitetura em camadas (domain, application, infrastructure, presentation, bootstrap) com composition root.
- Primeiro acesso com política de senha, login, bloqueio de sessão e bloqueio progressivo por falhas.
- Cofre `vault.json` com hash Argon2id e parâmetros de KDF versionados.
- Banco SQLite criptografado com SQLCipher (chave derivada com Argon2id), fallback visível para SQLite comum.
- Migrações versionadas, backup e restauração com verificação de integridade.
- Diretórios monitorados e scanner sem execução, com detecção de ciclos, exclusões configuráveis, pausa e
  cancelamento.
- Catálogo de ferramentas com busca, filtros, tags, favoritos, edição manual e manifesto `atrox-tool.toml`.
- Manifesto v1: `tool.id` único no catálogo, `[compatibility] minimum_atrox_version` com bloqueio de execução,
  sinônimos de categoria, perfil sugerido exibido como não aprovado, `atrox tools approve` e botão "Revisar e
  aprovar", avisos do manifesto na varredura (CLI e aplicativo) e migração de esquema 2.
- Parâmetros tipados `[[parameters]]` (`file`, `directory`, `text`, `integer`, `choice`, `flag`): validação no
  domínio, checagem de existência de arquivo e diretório no plano, argumentos `--flag=valor` sem shell,
  `atrox run --param nome=valor`, formulário na revisão de execução, tabela em `atrox tools show` e migração de
  esquema 3.
- Página da ferramenta no aplicativo e `atrox tools show` remodelado: estado derivado no domínio, integridade
  verificada na hora contra o hash fixado, data de aprovação do perfil (migração de esquema 4), parâmetros
  preenchidos levados à revisão do plano, última execução com o fim da saída sanitizado e mascarado, e próximo
  passo recomendado.
- Perfis de execução, plano de execução revisável, execução controlada com ambiente mínimo, timeout, limite de
  saída e verificação de hash.
- Histórico de execuções, logs por execução e trilha de auditoria com redação de segredos.
- Laboratórios QEMU/KVM via `virsh`: estado, iniciar, desligar, snapshots e avaliação de isolamento.
- Relatórios Markdown indexados e exportação do catálogo sem segredos.
- CLI com Typer e Rich, modo comando e modo interativo.
- Aplicativo desktop PySide6 com tema escuro.
- Instalador e inicializador `run.sh`, `run.ps1` e `run.cmd`: detecção de sistema, escolha entre aplicativo
  desktop e CLI, código-fonte ou binário, estado em `.atrox/install.toml`, atalho opcional e remoção assistida.
- Build de binários standalone com PyInstaller para Linux e Windows.
- Documentação: arquitetura, modelo de ameaças, guia do usuário, instalação e desenvolvimento.

### Em desenvolvimento

- Execução isolada em container e VM.
- Terminal interativo completo.
- Catálogo de amostras do Malware Lab.
- Exportação de relatórios em PDF.

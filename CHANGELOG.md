# Changelog

Todas as mudanças relevantes do ATROX são registradas neste arquivo.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e o projeto adota
[Versionamento Semântico](https://semver.org/lang/pt-BR/). As tags do ATROX têm o formato `vX.Y.Z`; cada
ferramenta em `CyberSec/` tem versão e CHANGELOG próprios, com tags `pasta-da-ferramenta/vX.Y.Z`. O processo de
lançamento está em [docs/releases.md](docs/releases.md).

## [Não lançado]

### Adicionado

- Resultado estruturado `[output] format = "json"`: arquivo privado e exclusivo em `ATROX_RESULT_FILE`, leitura
  segura de no máximo 64 KiB sem seguir links, campos sanitizados e mascarados exibidos como texto na sessão de
  execução, em `atrox run` e na página da ferramenta, e migração de esquema 5.
- `atrox new-tool <categoria> <nome>`: gera a pasta de uma nova ferramenta no padrão (manifesto, `main.py`,
  README, CHANGELOG, `pyproject.toml` e testes) que já passa no CI e é catalogada sem avisos; somente arquivos
  locais, escrita exclusiva sem seguir links, nenhuma pasta sobrescrita, perfil sugerido conforme o risco da
  categoria e registro na auditoria.
- Segunda ferramenta oficial: ATROX Tech Fingerprint 0.1.0 em `CyberSec/Recon/tech-fingerprint`, com CHANGELOG
  próprio e tag `tech-fingerprint/v0.1.0`.
- Terceira ferramenta oficial: ATROX ASN Explorer 0.1.0 em `CyberSec/Recon/asn-explorer`, com CHANGELOG próprio
  e tag `asn-explorer/v0.1.0`.
- Quarta ferramenta oficial: ATROX Port Inventory 0.1.0 em `CyberSec/Recon/port-inventory`, com CHANGELOG próprio
  e tag `port-inventory/v0.1.0`.
- Quinta ferramenta oficial: ATROX Metadata Extractor 0.1.0 em `CyberSec/Recon/metadata-extractor`, com CHANGELOG
  próprio e tag `metadata-extractor/v0.1.0`.
- Sexta ferramenta oficial: ATROX URL Collector 0.1.0 em `CyberSec/Recon/url-collector`, com CHANGELOG próprio e tag
  `url-collector/v0.1.0`.
- Sétima ferramenta oficial: ATROX Network Mapper 0.1.0 em `CyberSec/Network/network-mapper`, primeira da categoria
  `network`, com CHANGELOG próprio e tag `network-mapper/v0.1.0`.
- Oitava ferramenta oficial: ATROX Exposure Report 0.1.0 em `CyberSec/Reports/exposure-report`, primeira da
  categoria `reports`, com CHANGELOG próprio e tag `exposure-report/v0.1.0`. Com ela a lista OSINT está completa.
- Nona ferramenta oficial: ATROX Web Inspector 0.1.0 em `CyberSec/Pentest/web-inspector`, primeira da categoria `pentest`,
  com CHANGELOG próprio e tag `web-inspector/v0.1.0`.
- Décima ferramenta oficial: ATROX TLS Auditor 0.1.0 em `CyberSec/Pentest/tls-auditor`,
  com CHANGELOG próprio e tag `tls-auditor/v0.1.0`.
- Décima primeira ferramenta oficial: ATROX JWT Inspector 0.1.0 em `CyberSec/Pentest/jwt-inspector`,
  com CHANGELOG próprio e tag `jwt-inspector/v0.1.0`.
- Décima segunda ferramenta oficial: ATROX HTTP Request Lab 0.1.0 em `CyberSec/Pentest/http-request-lab`,
  com CHANGELOG próprio e tag `http-request-lab/v0.1.0`.
- Décima terceira ferramenta oficial: ATROX API Mapper 0.1.0 em `CyberSec/Pentest/api-mapper`,
  com CHANGELOG próprio e tag `api-mapper/v0.1.0`.
- Ícone do executável no Windows em `packaging/icons/atrox.ico`.

### Alterado

- Nova identidade visual: logo nova no aplicativo, no atalho e no README, e tema vermelho sobre fundo preto no
  aplicativo e na CLI. Informação passou a usar prata, e falhas e riscos usam coral, para não se confundirem com o
  vermelho da marca.
- Na CLI, o risco médio aparece em âmbar e o alto na cor de falha, como já era no aplicativo.

### Corrigido

- Mascaramento do histórico: `--authorized-public`, `--passive-sources` e palavras parecidas não escondem mais o
  argumento seguinte.

### Segurança

- Mascaramento do histórico: um segredo informado depois de duas opções sensíveis seguidas, como
  `--password-stdin --password VALOR`, não fica mais visível.

## [0.1.0] - 2026-12-17

Primeira versão alfa.

### Adicionado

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
- Integração contínua no GitHub Actions: ruff, mypy e pytest do núcleo em Python 3.11 e 3.14, verificação de
  cada ferramenta em `CyberSec/`, bloqueio de arquivos proibidos (segredos, bancos, logs, capturas, amostras e
  binários) e conferência de versões, CHANGELOG e tags. Release criada a partir da tag somente com o CI verde.
- Regras de proteção prontas para importar no GitHub (`.github/rulesets/`): merge na `main` só por pull request
  com o CI verde e tags de versão imutáveis.
- Primeira ferramenta oficial: ATROX Recon 0.1.0 em `CyberSec/Recon/atrox-recon`, com CHANGELOG próprio.

### Em desenvolvimento

- Execução isolada em container e VM.
- Terminal interativo completo.
- Catálogo de amostras do Malware Lab.
- Exportação de relatórios em PDF.

[Não lançado]: https://github.com/primosec/atrox/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/primosec/atrox/releases/tag/v0.1.0

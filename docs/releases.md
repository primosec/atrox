# Versionamento, CI e releases

Como o ATROX e as ferramentas em `CyberSec/` são versionados, o que o CI verifica e como lançar uma versão.

## 1. Versionamento

O ATROX e cada ferramenta seguem o [Versionamento Semântico](https://semver.org/lang/pt-BR/), com versões
independentes.

| Componente | Onde fica a versão | CHANGELOG | Tag |
| --- | --- | --- | --- |
| ATROX (núcleo) | `pyproject.toml` e `src/atrox/__init__.py`, sempre iguais | `CHANGELOG.md` na raiz | `vX.Y.Z` |
| Ferramenta | `atrox-tool.toml` (`tool.version`) e a constante de versão do código da ferramenta | `CHANGELOG.md` na pasta da ferramenta | `pasta-da-ferramenta/vX.Y.Z` |

Exemplo: `v0.1.0` é o ATROX 0.1.0 e `atrox-recon/v0.1.0` é o ATROX Recon 0.1.0.

**Quando subir cada número**

| Mudança | Núcleo | Ferramenta |
| --- | --- | --- |
| Correção compatível | patch | patch |
| Funcionalidade nova compatível | minor | minor (módulo, alerta ou parâmetro novo) |
| Quebra de compatibilidade | major | major (parâmetro renomeado ou removido, formato de saída incompatível) |

Enquanto a versão for `0.x`, a API ainda pode mudar e a release sai marcada como pré-lançamento. A `1.0.0`
promete compatibilidade dali em diante.

**Regras do CHANGELOG** (formato [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/)):

- Toda mudança relevante entra em `## [Não lançado]` no mesmo pull request.
- A versão atual sempre tem a seção `## [X.Y.Z] - AAAA-MM-DD`. O CI recusa versão sem essa seção.
- O texto dessa seção vira, sem edição, a nota da release no GitHub.

**Ferramentas e o hash aprovado**: mudar a versão no manifesto não altera o hash do arquivo de entrada e não exige
nova aprovação no ATROX. Mudar o arquivo de entrada exige, como manda o modelo de segurança.

## 2. O que o CI verifica

O workflow [ci.yml](../.github/workflows/ci.yml) roda em todo push na `main` e em todo pull request:

| Job | Verificação |
| --- | --- |
| Higiene e versões | `packaging/repository_check.py` recusa arquivos proibidos rastreados (segredos, chaves, bancos, logs, capturas, dumps, discos, amostras, binários, `brain/`, `tools/`, `.atrox/`) e arquivos acima de 5 MiB, mesmo que alguém use `git add -f`. `packaging/release_check.py versions` confere se as versões do núcleo são iguais e se cada versão tem a seção no CHANGELOG |
| Núcleo (Python 3.11 e 3.14) | `pytest` completo com Qt sem tela; no 3.14 também `ruff check`, `ruff format --check`, `mypy` e `mypy --strict` do instalador e dos scripts de `packaging/` |
| Ferramentas (Python 3.11 e 3.14) | Para cada `CyberSec/*/*/atrox-tool.toml`: `ruff format --check`, `ruff check`, `mypy` e `pytest` dentro da pasta da ferramenta. Ferramenta sem `pyproject.toml` reprova |
| CI aprovado | Fica verde somente se todos os jobs acima passaram. É o único check exigido pela regra de proteção |

Os testes não acessam a rede. O CI usa somente o token padrão do GitHub, com permissão de leitura.

**Bloqueios locais.** O `.gitignore` também ignora amostras, quarentena, evidências e binários dentro de
`CyberSec/`. O verificador do CI cobre os casos em que o `.gitignore` é contornado.

## 3. Proteção da `main` (merge só com o CI verde)

As regras estão prontas em [.github/rulesets/](../.github/rulesets/):

| Arquivo | Efeito |
| --- | --- |
| `main.json` | `main` só recebe mudanças por pull request, com o check "CI aprovado" verde e a branch atualizada; sem push forçado e sem exclusão; ninguém tem exceção |
| `tags.json` | Tags `v*` e `*/v*` não podem ser apagadas nem movidas depois de publicadas |

Para ativar: GitHub > Settings > Rules > Rulesets > New ruleset > Import a ruleset, um arquivo por vez. Ou, pela
linha de comando: `gh api -X POST repos/primosec/atrox/rulesets --input .github/rulesets/main.json` e o mesmo para
`tags.json`.

**Disponibilidade:** rulesets e proteção de branch funcionam em repositório público em qualquer plano. Em
repositório **privado**, exigem GitHub Pro, Team ou Enterprise. No plano Free com repositório privado, o CI roda e
mostra o resultado em cada pull request, mas o GitHub não impede o merge.

Ative as regras **depois** do primeiro push com o CI verde. Com a `main.json` ativa, pushes diretos na `main` são
recusados e todo trabalho passa a seguir o fluxo da seção 4.

## 4. Fluxo de trabalho com a proteção ativa

```bash
git switch -c feat/nome-curto
git add caminho/dos/arquivos
git commit -m "Adiciona descrição curta no imperativo"
git push -u origin feat/nome-curto
gh pr create --fill
```

Quando o "CI aprovado" ficar verde, faça o merge pelo GitHub ou com `gh pr merge --squash --delete-branch`.

## 5. Como lançar uma versão

### 5.1 Núcleo

1. Num pull request: atualize a versão em `pyproject.toml` e em `src/atrox/__init__.py`, mova as entradas de
   `## [Não lançado]` para `## [X.Y.Z] - AAAA-MM-DD`, crie uma seção `## [Não lançado]` vazia acima dela e ajuste
   os links do fim do CHANGELOG. Atualize as versões suportadas em `SECURITY.md` quando mudar o minor ou o major.
2. Confira localmente: `.venv/bin/python packaging/release_check.py versions`.
3. Faça o merge com o CI verde.
4. Crie e publique a tag na `main` atualizada:

```bash
git switch main
git pull --ff-only
git tag -a vX.Y.Z -m "ATROX X.Y.Z"
git push origin vX.Y.Z
```

### 5.2 Ferramenta

O processo é o mesmo, com a versão no `atrox-tool.toml` e na constante do código, o CHANGELOG da pasta da
ferramenta e a tag `pasta-da-ferramenta/vX.Y.Z`:

```bash
git tag -a atrox-recon/vX.Y.Z -m "ATROX Recon X.Y.Z"
git push origin atrox-recon/vX.Y.Z
```

### 5.3 O que acontece depois do push da tag

O workflow [release.yml](../.github/workflows/release.yml) roda o CI completo de novo no commit da tag. Se passar,
confere se a tag corresponde à versão do componente e cria a release no GitHub com o título "Nome X.Y.Z" e as notas
tiradas da seção do CHANGELOG. Versões `0.x` saem como pré-lançamento. Tag que não corresponde a nenhuma versão
reprova, e a release não é criada.

Se o workflow reprovar, corrija com um novo pull request e crie uma tag de **patch** nova. Não mova tags
publicadas; a regra `tags.json` impede isso.

## 6. Custos do GitHub Actions

| Repositório | Custo |
| --- | --- |
| Público | Gratuito e sem limite de minutos nos runners padrão |
| Privado no plano Free | 2.000 minutos por mês em Linux incluídos. Sem forma de pagamento cadastrada, os jobs param quando a cota acaba, sem cobrança |
| Privado no plano Pro | 3.000 minutos por mês incluídos, além de rulesets e proteção de branch |

O CI usa somente runners Linux, que contam 1 minuto por minuto. O cache do pip reduz o tempo de instalação.
Confira o consumo em Settings > Billing and plans.

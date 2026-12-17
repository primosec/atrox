# Como contribuir

Obrigado pelo interesse em contribuir com o ATROX. Este projeto lida com ferramentas de segurança ofensiva e
defensiva, então qualidade e segurança vêm antes de velocidade.

## Antes de começar

- Leia [docs/architecture.md](docs/architecture.md) e [docs/development.md](docs/development.md).
- Vulnerabilidades seguem o processo privado de [SECURITY.md](SECURITY.md), nunca issues públicas.
- Mudanças grandes começam com uma issue descrevendo o problema, a proposta e o impacto em segurança.

## Ambiente

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --editable ".[dev]"
```

## Regras de código

- Python 3.11 ou superior, tipagem completa, aprovado em `mypy --strict`.
- Zero comentários e zero docstrings: nomes claros e funções pequenas explicam o código.
- Clean Architecture: `domain` não importa nada de fora; `application` importa somente `domain`;
  `presentation` não importa `infrastructure` diretamente.
- Nunca `shell=True`, `os.system`, `eval`, `exec` ou `pickle` de dados externos.
- Mensagens ao usuário em português com acentuação correta. Sem emojis.
- Nenhum segredo, banco, log, dump, captura ou amostra no repositório.

## Checklist do pull request

```bash
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
.venv/bin/mypy --strict --explicit-package-bases installer packaging/build.py
.venv/bin/pytest
```

- Testes cobrindo o comportamento novo, inclusive os casos de falha e de segurança.
- Documentação atualizada (`README.md`, `docs/`, `CHANGELOG.md`).
- Descrição do impacto em segurança, mesmo que seja "nenhum".

## Commits

Mensagens no imperativo, curtas e descritivas, por exemplo `Adiciona verificação de hash antes da execução`.
Um assunto por commit.

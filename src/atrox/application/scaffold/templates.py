from __future__ import annotations

from string import Template

MANIFEST = Template("""[tool]
id = "$tool_id"
name = $toml_name
version = "$version"
description = $toml_description
category = "$category"
language = "python"
entrypoint = "main.py"
tags = ["$category"]

[execution]
profile = "$profile"

[compatibility]
minimum_atrox_version = "$atrox_version"

[[parameters]]
name = "target"
label = "Alvo"
type = "text"
flag = "--target"
required = true
description = "Valor que a ferramenta vai processar."

[output]
format = "json"
""")

ENTRYPOINT = Template("""from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

TOOL_ID = "$tool_id"
TOOL_NAME = "$python_name"
TOOL_VERSION = "$version"
RESULT_FILE_VARIABLE = "ATROX_RESULT_FILE"
MAX_TARGET_LENGTH = 4096
EXIT_SUCCESS = 0
EXIT_USAGE = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=TOOL_NAME)
    parser.add_argument("--target", required=True, help="valor que a ferramenta vai processar")
    parser.add_argument("--version", action="version", version=f"{TOOL_NAME} {TOOL_VERSION}")
    return parser


def analyze(target: str) -> dict[str, object]:
    return {"Alvo": target, "Caracteres": len(target)}


def write_result(result: Mapping[str, object], environment: Mapping[str, str]) -> None:
    destination = environment.get(RESULT_FILE_VARIABLE)
    if not destination:
        return
    with Path(destination).open("w", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False)


def main(argv: Sequence[str] | None = None, environment: Mapping[str, str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    target = str(arguments.target).strip()
    if not target or len(target) > MAX_TARGET_LENGTH:
        sys.stderr.write(f"Alvo vazio ou acima de {MAX_TARGET_LENGTH} caracteres\\n")
        return EXIT_USAGE
    result = analyze(target)
    for name, value in result.items():
        sys.stdout.write(f"{name}: {value}\\n")
    write_result(result, os.environ if environment is None else environment)
    return EXIT_SUCCESS


if __name__ == "__main__":
    sys.exit(main())
""")

README = Template("""# $name

$description

| Item | Valor |
| --- | --- |
| Identificador no ATROX | `$tool_id` |
| Categoria | `$category` |
| Versão | $version |
| Perfil sugerido | `$profile` (sugestão; a aprovação é sempre manual) |

## Uso

```bash
python3 main.py --target=exemplo
```

| Parâmetro | Obrigatório | Descrição |
| --- | --- | --- |
| `--target` | sim | Valor que a ferramenta vai processar |

A saída mostra uma linha por campo em `stdout`. Quando a variável `ATROX_RESULT_FILE` existe, o mesmo resultado é
gravado nesse arquivo como objeto JSON, que o ATROX exibe na seção "Resultado (produzido pela ferramenta)".

Códigos de saída: `0` em sucesso e `2` em uso inválido.

## Escopo autorizado

Use somente em sistemas, redes e dados que você tem autorização por escrito para analisar. Registre o escopo
antes de cada uso.

## No ATROX

1. `atrox scan` cataloga a ferramenta. Nada é executado na varredura.
2. Revise o código e aprove o perfil sugerido com `atrox tools approve <ID>`. O hash de `main.py` é fixado.
3. `atrox run <ID> --param target=exemplo` mostra o plano e pede confirmação antes de executar.

Toda alteração em `main.py` bloqueia a execução até uma nova aprovação.

## Desenvolvimento

```bash
ruff format --check . && ruff check . && mypy && pytest
```

Dependências: somente a biblioteca padrão do Python. Se precisar de um pacote, fixe a versão em
`requirements.txt` (`pacote==1.2.3`) e documente aqui. O ATROX não instala dependências.

Ao mudar a versão, atualize juntos `atrox-tool.toml`, `TOOL_VERSION` em `main.py` e a seção correspondente do
`CHANGELOG.md`.
""")

CHANGELOG = Template("""# Changelog do $name

Todas as mudanças relevantes do $name (`$tool_id`) são registradas neste arquivo.

O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e a ferramenta adota
[Versionamento Semântico](https://semver.org/lang/pt-BR/), independente da versão do ATROX. As tags desta
ferramenta têm o formato `$folder/vX.Y.Z`.

## [Não lançado]

## [$version] - $date

### Adicionado

- Estrutura inicial gerada pelo `atrox new-tool`, no padrão de ferramentas do ATROX.
""")

PROJECT = Template("""[tool.ruff]
line-length = 120
target-version = "py311"
src = ["."]

[tool.ruff.lint]
select = [
    "E", "W", "F", "I", "N", "UP", "B", "S", "C4", "SIM", "RET", "PTH", "PL", "RUF", "ERA", "TID", "ARG", "PIE", "T20",
]
ignore = ["PLR0913", "PLR2004", "PLR0911", "RUF001", "RUF002", "RUF003"]

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S101", "S603", "PLR2004", "ARG001", "ARG002", "ARG005", "S105", "S106"]

[tool.ruff.lint.isort]
known-first-party = ["main", "tests"]

[tool.ruff.lint.flake8-tidy-imports]
ban-relative-imports = "all"

[tool.mypy]
python_version = "3.11"
strict = true
warn_unreachable = true
files = ["main.py", "tests"]

[[tool.mypy.overrides]]
module = ["atrox", "atrox.*"]
ignore_missing_imports = true

[tool.pytest.ini_options]
minversion = "8.0"
testpaths = ["tests"]
pythonpath = ["."]
addopts = "-ra --strict-markers -p no:cacheprovider"
""")

CONFTEST = Template("""from __future__ import annotations

import socket
from typing import NoReturn

import pytest


def _refuse_network(*_args: object, **_kwargs: object) -> NoReturn:
    raise RuntimeError("Acesso à rede bloqueado durante os testes")


@pytest.fixture(autouse=True)
def block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(socket.socket, "connect", _refuse_network)
    monkeypatch.setattr(socket.socket, "connect_ex", _refuse_network)
    monkeypatch.setattr(socket.socket, "sendto", _refuse_network)
    monkeypatch.setattr(socket, "create_connection", _refuse_network)
    monkeypatch.setattr(socket, "getaddrinfo", _refuse_network)
""")

TESTS = Template("""from __future__ import annotations

import json
import tomllib
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from main import EXIT_SUCCESS, EXIT_USAGE, RESULT_FILE_VARIABLE, TOOL_ID, TOOL_NAME, TOOL_VERSION, main

TOOL_ROOT = Path(__file__).resolve().parent.parent
MANIFEST = TOOL_ROOT / "atrox-tool.toml"
CHANGELOG = TOOL_ROOT / "CHANGELOG.md"


@pytest.fixture(scope="module")
def manifest() -> dict[str, Any]:
    with MANIFEST.open("rb") as stream:
        return tomllib.load(stream)


def test_manifest_identity_matches_code(manifest: dict[str, Any]) -> None:
    tool = manifest["tool"]

    assert tool["id"] == TOOL_ID
    assert tool["name"] == TOOL_NAME
    assert tool["version"] == TOOL_VERSION
    assert tool["id"].split(".")[0] == tool["category"]
    assert (TOOL_ROOT / tool["entrypoint"]).is_file()


def test_version_is_released_in_changelog() -> None:
    heading = f"## [{TOOL_VERSION}] - "
    lines = CHANGELOG.read_text(encoding="utf-8").splitlines()
    released = [line.removeprefix(heading) for line in lines if line.startswith(heading)]

    assert "## [Não lançado]" in lines
    assert len(released) == 1
    assert date.fromisoformat(released[0])


def test_result_file_receives_json_object(tmp_path: Path) -> None:
    destination = tmp_path / "result.json"
    destination.touch()

    code = main(["--target=exemplo"], {RESULT_FILE_VARIABLE: str(destination)})

    assert code == EXIT_SUCCESS
    assert json.loads(destination.read_text(encoding="utf-8")) == {"Alvo": "exemplo", "Caracteres": 7}


def test_runs_without_atrox(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--target=exemplo"], {}) == EXIT_SUCCESS
    assert "Alvo: exemplo" in capsys.readouterr().out


def test_blank_target_is_rejected() -> None:
    assert main(["--target=   "], {}) == EXIT_USAGE


def test_manifest_is_accepted_by_atrox_reader() -> None:
    reader_module = pytest.importorskip("atrox.infrastructure.filesystem.manifest_reader")

    manifest = reader_module.ManifestReader().read(MANIFEST)

    assert manifest is not None
    assert manifest.warnings == ()
    assert manifest.tool_id == TOOL_ID
""")

from __future__ import annotations

import os
from pathlib import Path

import pytest

from atrox.domain.entities import MANIFEST_FILE_NAME
from atrox.infrastructure.filesystem.manifest_reader import MAX_MANIFEST_BYTES, ManifestReader, is_safe_relative_path

pytestmark = pytest.mark.unit

VALID_MANIFEST = """
[tool]
name = "Exemplo de ferramenta"
description = "Ferramenta de laboratório"
version = "1.0.0"
category = "pentest"
language = "python"
entrypoint = "src/main.py"
tags = ["web", "lab"]

[execution]
profile = "vm-lab"
requires_confirmation = false
"""


def _write_manifest(directory: Path, content: str) -> Path:
    manifest = directory / MANIFEST_FILE_NAME
    manifest.write_text(content, encoding="utf-8")
    return manifest


def test_reads_complete_manifest(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text("print(1)\n")

    manifest = ManifestReader().read(_write_manifest(tmp_path, VALID_MANIFEST))

    assert manifest is not None
    assert manifest.name == "Exemplo de ferramenta"
    assert manifest.description == "Ferramenta de laboratório"
    assert manifest.version == "1.0.0"
    assert manifest.category == "pentest"
    assert manifest.language == "python"
    assert manifest.entrypoint == "src/main.py"
    assert manifest.tags == ("web", "lab")
    assert manifest.profile == "vm-lab"
    assert manifest.requires_confirmation is False


def test_empty_manifest_yields_defaults(tmp_path: Path) -> None:
    manifest = ManifestReader().read(_write_manifest(tmp_path, ""))

    assert manifest is not None
    assert manifest.name == ""
    assert manifest.requires_confirmation is True


@pytest.mark.parametrize(
    "content",
    [
        "[tool\nname = 'x'",
        "[tool]\nname = 1\n",
        "[tool]\ntags = 'web'\n",
        "[tool]\ntags = [1, 2]\n",
        "tool = 'not a table'\n",
        "[execution]\nrequires_confirmation = 'yes'\n",
        "[tool]\nentrypoint = '/etc/passwd'\n",
        "[tool]\nentrypoint = '../outside.py'\n",
        "[tool]\nentrypoint = 'C:\\\\Windows\\\\evil.exe'\n",
        "[tool]\nentrypoint = 'a\\\\..\\\\..\\\\evil.py'\n",
        "[tool]\nname = '" + "x" * 500 + "'\n",
    ],
)
def test_rejects_invalid_manifest(tmp_path: Path, content: str) -> None:
    assert ManifestReader().read(_write_manifest(tmp_path, content)) is None


def test_rejects_manifest_larger_than_limit(tmp_path: Path) -> None:
    content = "[tool]\ndescription = 'x'\n" + "#" * (MAX_MANIFEST_BYTES + 1)

    assert ManifestReader().read(_write_manifest(tmp_path, content)) is None


def test_rejects_non_utf8_manifest(tmp_path: Path) -> None:
    manifest = tmp_path / MANIFEST_FILE_NAME
    manifest.write_bytes(b"[tool]\nname = '\xff\xfe'\n")

    assert ManifestReader().read(manifest) is None


@pytest.mark.skipif(os.name != "posix", reason="requer links simbólicos POSIX")
def test_rejects_entrypoint_symlink_escaping_directory(tmp_path: Path) -> None:
    tool_dir = tmp_path / "tool"
    tool_dir.mkdir()
    outside = tmp_path / "outside.py"
    outside.write_text("print(1)\n")
    (tool_dir / "main.py").symlink_to(outside)

    assert ManifestReader().read(_write_manifest(tool_dir, "[tool]\nentrypoint = 'main.py'\n")) is None


@pytest.mark.skipif(os.name != "posix", reason="requer links simbólicos POSIX")
def test_rejects_manifest_that_is_symlink(tmp_path: Path) -> None:
    real = tmp_path / "real.toml"
    real.write_text("[tool]\nname = 'x'\n")
    tool_dir = tmp_path / "tool"
    tool_dir.mkdir()
    (tool_dir / MANIFEST_FILE_NAME).symlink_to(real)

    assert ManifestReader().read(tool_dir / MANIFEST_FILE_NAME) is None


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("main.py", True),
        ("src/main.py", True),
        ("src\\main.py", True),
        ("/abs/main.py", False),
        ("../main.py", False),
        ("src/../../main.py", False),
        ("C:\\main.py", False),
        ("\\\\server\\share\\main.py", False),
    ],
)
def test_safe_relative_path_rules(value: str, expected: bool) -> None:
    assert is_safe_relative_path(value) is expected


MANIFEST_V1 = """
[tool]
id = "forensics.hash_identifier"
name = "Hash Identifier"
category = "forensics"
entrypoint = "main.py"

[execution]
profile = "host-safe"

[compatibility]
minimum_atrox_version = "0.1.0"

[[parameters]]
name = "file"
type = "file"

[output]
format = "json"
"""


def test_reads_identifier_compatibility_and_output_without_warnings(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("print(1)\n")

    manifest = ManifestReader().read(_write_manifest(tmp_path, MANIFEST_V1))

    assert manifest is not None
    assert manifest.tool_id == "forensics.hash_identifier"
    assert manifest.minimum_atrox_version == "0.1.0"
    assert manifest.profile == "host-safe"
    assert manifest.output_format == "json"
    assert manifest.warnings == ()


def test_warns_about_unknown_sections_and_fields(tmp_path: Path) -> None:
    content = """
[tool]
name = "x"
categoria = "forensics"

[atrox]
minimum_version = "1.0.0"
execution_profile = "host-safe"

[execution]
execution_profile = "host-safe"
requires_confirmation = false
"""
    manifest = ManifestReader().read(_write_manifest(tmp_path, content))

    assert manifest is not None
    assert manifest.profile == ""
    assert manifest.warnings == (
        "Seção [atrox] desconhecida no manifesto; ignorada",
        "Campo tool.categoria desconhecido no manifesto; ignorado",
        "Campo execution.execution_profile desconhecido no manifesto; ignorado",
        "execution.requires_confirmation = false é ignorado; a confirmação é sempre obrigatória",
    )


def test_warning_labels_are_sanitized_and_truncated(tmp_path: Path) -> None:
    long_key = "k" * 80
    content = f'["sec\\u001b[31m"]\nx = 1\n\n[tool]\n{long_key} = "v"\n'

    manifest = ManifestReader().read(_write_manifest(tmp_path, content))

    assert manifest is not None
    assert "\x1b" not in "".join(manifest.warnings)
    assert manifest.warnings[0] == "Seção [sec?[31m] desconhecida no manifesto; ignorada"
    assert manifest.warnings[1] == f"Campo tool.{'k' * 37}... desconhecido no manifesto; ignorado"


def test_warnings_are_capped(tmp_path: Path) -> None:
    content = "\n".join(f"[section{index}]\nx = 1" for index in range(50))

    manifest = ManifestReader().read(_write_manifest(tmp_path, content))

    assert manifest is not None
    assert len(manifest.warnings) == 20


@pytest.mark.parametrize(
    "content",
    [
        "compatibility = '0.1.0'\n",
        "[compatibility]\nminimum_atrox_version = 1\n",
        "[tool]\nid = 42\n",
        "[tool]\nid = '" + "x" * 500 + "'\n",
    ],
)
def test_rejects_manifest_with_invalid_v1_types(tmp_path: Path, content: str) -> None:
    assert ManifestReader().read(_write_manifest(tmp_path, content)) is None


PARAMETERS_MANIFEST = """
[[parameters]]
name = "file"
label = "Arquivo para analisar"
type = "file"
flag = "--file"
required = true

[[parameters]]
name = "algorithm"
type = "choice"
choices = ["sha256", "md5"]
default = "sha256"
flag = "--algorithm"

[[parameters]]
name = "verbose"
type = "flag"
flag = "--verbose"
default = true

[[parameters]]
name = "count"
type = "integer"
flag = "--count"
minimum = 1
maximum = 5
default = 2
"""


def test_reads_typed_parameters(tmp_path: Path) -> None:
    manifest = ManifestReader().read(_write_manifest(tmp_path, PARAMETERS_MANIFEST))

    assert manifest is not None
    assert manifest.warnings == ()
    assert [(item.name, item.kind.value, item.flag, item.default) for item in manifest.parameters] == [
        ("file", "file", "--file", None),
        ("algorithm", "choice", "--algorithm", "sha256"),
        ("verbose", "flag", "--verbose", "true"),
        ("count", "integer", "--count", "2"),
    ]
    assert manifest.parameters[0].required
    assert manifest.parameters[3].maximum == 5


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        ("[parameters]\nname = 'x'\n", "declare cada parâmetro com [[parameters]]"),
        ("[[parameters]]\nname = 'x'\ntype = 'shell'\n", "tipo 'shell' desconhecido no parâmetro 1"),
        ("[[parameters]]\nname = 'X'\ntype = 'text'\n", "Nome de parâmetro inválido"),
        ("[[parameters]]\nname = 'x'\ntype = 'text'\nrequired = 'sim'\n", "required precisa ser true ou false"),
        ("[[parameters]]\nname = 'x'\ntype = 'text'\ndefault = 1.5\n", "default precisa ser texto"),
        ("[[parameters]]\nname = 'x'\ntype = 'integer'\nminimum = true\n", "minimum precisa ser inteiro"),
        ("[[parameters]]\nname = 'x'\ntype = 'choice'\nchoices = [1]\n", "choices precisa ser uma lista"),
        ("[[parameters]]\nname = 'x'\ntype = 'text'\n[[parameters]]\nname = 'x'\ntype = 'text'\n", "repetidos"),
        ("".join(f"[[parameters]]\nname = 'p{i}'\ntype = 'text'\nflag = '--p{i}'\n" for i in range(33)), "limite"),
    ],
)
def test_invalid_parameters_are_dropped_with_warning(tmp_path: Path, content: str, reason: str) -> None:
    manifest = ManifestReader().read(_write_manifest(tmp_path, "[tool]\nname = 'ok'\n" + content))

    assert manifest is not None
    assert manifest.name == "ok"
    assert manifest.parameters == ()
    assert manifest.warnings[-1].startswith("Parâmetros do manifesto ignorados")
    assert reason in manifest.warnings[-1]


def test_unknown_parameter_field_warns_but_keeps_parameters(tmp_path: Path) -> None:
    content = "[[parameters]]\nname = 'target'\ntype = 'text'\nrequired = true\nplaceholder = 'ip'\n"

    manifest = ManifestReader().read(_write_manifest(tmp_path, content))

    assert manifest is not None
    assert [item.name for item in manifest.parameters] == ["target"]
    assert manifest.warnings == ("Campo parameters.placeholder desconhecido no parâmetro 1; ignorado",)


def test_unknown_output_field_warns_and_keeps_format(tmp_path: Path) -> None:
    content = """
[tool]
name = "x"

[output]
format = "json"
schema = "v2"
"""

    manifest = ManifestReader().read(_write_manifest(tmp_path, content))

    assert manifest is not None
    assert manifest.output_format == "json"
    assert manifest.warnings == ("Campo output.schema desconhecido no manifesto; ignorado",)


def test_manifest_without_output_has_empty_format(tmp_path: Path) -> None:
    manifest = ManifestReader().read(_write_manifest(tmp_path, '[tool]\nname = "x"\n'))

    assert manifest is not None
    assert manifest.output_format == ""

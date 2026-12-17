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

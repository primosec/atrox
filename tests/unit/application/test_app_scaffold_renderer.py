from __future__ import annotations

import ast
import tomllib
from datetime import date
from typing import Any

import pytest

from atrox.application.scaffold import ENTRYPOINT_NAME, render_tool_files, toml_string
from atrox.domain.entities import MANIFEST_FILE_NAME, ScaffoldFile, ToolBlueprint
from atrox.domain.value_objects import SemanticVersion

EXPECTED_FILES = (
    MANIFEST_FILE_NAME,
    ENTRYPOINT_NAME,
    "README.md",
    "CHANGELOG.md",
    "pyproject.toml",
    "requirements.txt",
    "tests/__init__.py",
    "tests/conftest.py",
    "tests/test_main.py",
)
TRICKY_DESCRIPTION = 'Lê "C:\\amostras\\x" e """aspas""" com $HOME e ${valor} sem interpretar'


def blueprint(**overrides: Any) -> ToolBlueprint:
    values: dict[str, Any] = {
        "category": "forensics",
        "folder_name": "hash-identifier",
        "display_name": "Hash Identifier (análise)",
        "description": TRICKY_DESCRIPTION,
        "suggested_profile": "host-safe",
        "minimum_atrox_version": SemanticVersion(0, 3, 1),
        "created_on": date(2026, 12, 18),
    }
    values.update(overrides)
    return ToolBlueprint(**values)


def files_of(created: ToolBlueprint) -> dict[str, str]:
    return {str(file.path): file.content for file in render_tool_files(created)}


def test_renders_the_standard_tool_layout() -> None:
    files = render_tool_files(blueprint())

    assert tuple(str(file.path) for file in files) == EXPECTED_FILES
    assert all(isinstance(file, ScaffoldFile) for file in files)


def test_manifest_round_trips_values_with_quotes_and_backslashes() -> None:
    manifest = tomllib.loads(files_of(blueprint())[MANIFEST_FILE_NAME])

    assert manifest["tool"] == {
        "id": "forensics.hash_identifier",
        "name": "Hash Identifier (análise)",
        "version": "0.1.0",
        "description": TRICKY_DESCRIPTION,
        "category": "forensics",
        "language": "python",
        "entrypoint": ENTRYPOINT_NAME,
        "tags": ["forensics"],
    }
    assert manifest["execution"] == {"profile": "host-safe"}
    assert manifest["compatibility"] == {"minimum_atrox_version": "0.3.1"}
    assert manifest["output"] == {"format": "json"}
    assert [parameter["name"] for parameter in manifest["parameters"]] == ["target"]


def test_manifest_carries_the_critical_profile_suggestion() -> None:
    created = blueprint(category="malware", suggested_profile="malware-analysis-vm")

    manifest = tomllib.loads(files_of(created)[MANIFEST_FILE_NAME])

    assert manifest["tool"]["id"] == "malware.hash_identifier"
    assert manifest["execution"] == {"profile": "malware-analysis-vm"}


def test_entrypoint_is_valid_python_with_matching_constants() -> None:
    tree = ast.parse(files_of(blueprint())[ENTRYPOINT_NAME], feature_version=(3, 11))
    constants = {
        target.id: node.value.value
        for node in tree.body
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
        for target in node.targets
        if isinstance(target, ast.Name)
    }

    assert constants["TOOL_ID"] == "forensics.hash_identifier"
    assert constants["TOOL_NAME"] == "Hash Identifier (análise)"
    assert constants["TOOL_VERSION"] == "0.1.0"
    assert constants["RESULT_FILE_VARIABLE"] == "ATROX_RESULT_FILE"


def test_description_never_reaches_python_source() -> None:
    files = files_of(blueprint())

    assert TRICKY_DESCRIPTION not in files[ENTRYPOINT_NAME]
    assert TRICKY_DESCRIPTION not in files["tests/test_main.py"]


def test_generated_python_files_parse_on_the_oldest_supported_version() -> None:
    for path, content in files_of(blueprint()).items():
        if path.endswith(".py"):
            ast.parse(content, filename=path, feature_version=(3, 11))


def test_changelog_has_unreleased_and_dated_release_sections() -> None:
    changelog = files_of(blueprint())["CHANGELOG.md"]

    assert "## [Não lançado]" in changelog.splitlines()
    assert "## [0.1.0] - 2026-12-18" in changelog.splitlines()
    assert "`hash-identifier/vX.Y.Z`" in changelog


def test_text_files_end_with_a_single_newline() -> None:
    for path, content in files_of(blueprint()).items():
        if content:
            assert content.endswith("\n"), path
            assert not content.endswith("\n\n"), path


def test_generated_files_have_no_comments() -> None:
    for path, content in files_of(blueprint()).items():
        if path.endswith((".py", ".toml")):
            assert not any(line.lstrip().startswith("#") for line in content.splitlines()), path


@pytest.mark.parametrize(
    ("value", "expected"),
    [("simples", '"simples"'), ('a"b', '"a\\"b"'), ("c:\\x", '"c:\\\\x"'), ("", '""')],
)
def test_toml_string_escapes_quotes_and_backslashes(value: str, expected: str) -> None:
    assert toml_string(value) == expected
    assert tomllib.loads(f"value = {toml_string(value)}")["value"] == value

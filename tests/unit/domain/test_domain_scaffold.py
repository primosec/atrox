from __future__ import annotations

from datetime import date
from pathlib import PurePosixPath
from typing import Any

import pytest

from atrox.domain.entities import (
    INITIAL_TOOL_VERSION,
    ScaffoldFile,
    ToolBlueprint,
    display_name_from,
    ensure_folder_name,
    ensure_plain_text,
)
from atrox.domain.errors import DomainValidationError
from atrox.domain.services import (
    DISPOSABLE_VM_PROFILE_SLUG,
    HOST_PROFILE_SLUG,
    SCAFFOLD_CATEGORIES,
    category_folder_for,
    resolve_scaffold_category,
    suggested_profile_for,
)
from atrox.domain.value_objects import RiskLevel, SemanticVersion


def blueprint(**overrides: Any) -> ToolBlueprint:
    values: dict[str, Any] = {
        "category": "forensics",
        "folder_name": "hash_identifier",
        "display_name": "Hash Identifier",
        "description": "Calcula hashes",
        "suggested_profile": HOST_PROFILE_SLUG,
        "minimum_atrox_version": SemanticVersion(0, 1, 0),
        "created_on": date(2026, 12, 18),
    }
    values.update(overrides)
    return ToolBlueprint(**values)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("hash_identifier", "hash_identifier"),
        ("  Hash-Identifier ", "hash-identifier"),
        ("a1", "a1"),
        ("x" * 48, "x" * 48),
    ],
)
def test_folder_name_is_normalized(raw: str, expected: str) -> None:
    assert ensure_folder_name(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["", "../escape", "1tool", "-tool", "tool-", "a--b", "a_-b", "ação", "tool name", "tool/name", "x" * 49, "."],
)
def test_folder_name_rejects_unsafe_or_ambiguous_names(raw: str) -> None:
    with pytest.raises(DomainValidationError, match="Nome de ferramenta inválido"):
        ensure_folder_name(raw)


def test_display_name_is_derived_from_folder_name() -> None:
    assert display_name_from("hash_identifier") == "Hash Identifier"
    assert display_name_from("port-scan2") == "Port Scan2"


@pytest.mark.parametrize(
    "raw",
    [
        "linha\nquebrada",
        "tab\tinterno",
        "inverte\u202etexto",
        "largura\u200bzero",
        "espaco\u00a0duro",
        "separador\u2028linha",
        "nulo\x00",
        "escape\x1b[31m",
    ],
)
def test_plain_text_rejects_control_and_invisible_characters(raw: str) -> None:
    with pytest.raises(DomainValidationError, match="caractere invisível"):
        ensure_plain_text(raw, "Descrição", 200)


def test_plain_text_rejects_empty_and_long_values() -> None:
    with pytest.raises(DomainValidationError, match="vazio"):
        ensure_plain_text("   ", "Descrição", 10)
    with pytest.raises(DomainValidationError, match="acima de 10"):
        ensure_plain_text("x" * 11, "Descrição", 10)


def test_plain_text_keeps_accents_and_punctuation() -> None:
    assert ensure_plain_text('  Ação "rápida" C:\\dados  ', "Descrição", 200) == 'Ação "rápida" C:\\dados'


def test_blueprint_identifier_uses_underscores() -> None:
    created = blueprint(folder_name="hash-identifier")

    assert str(created.identifier) == "forensics.hash_identifier"
    assert created.version == INITIAL_TOOL_VERSION


@pytest.mark.parametrize("display_name", ['Nome "citado"', "Barra\\invertida", "Nome; rm -rf", " Espaço"])
def test_blueprint_rejects_display_names_unsafe_for_generated_code(display_name: str) -> None:
    with pytest.raises(DomainValidationError, match="Nome exibido"):
        blueprint(display_name=display_name)


def test_blueprint_accepts_accented_display_name() -> None:
    assert blueprint(display_name="Análise de Evidências (v2)").display_name == "Análise de Evidências (v2)"


def test_blueprint_rejects_non_normalized_values() -> None:
    with pytest.raises(DomainValidationError, match="forma normalizada"):
        blueprint(folder_name="Hash_Identifier")
    with pytest.raises(DomainValidationError, match="extremidades"):
        blueprint(description="texto ")
    with pytest.raises(DomainValidationError, match="perfil sugerido"):
        blueprint(suggested_profile="")
    with pytest.raises(DomainValidationError, match="Identificador"):
        blueprint(category="Forensics")


@pytest.mark.parametrize("path", [".", "/etc/passwd", "../fora.py", "tests/../../fora.py", "tests/.."])
def test_scaffold_file_rejects_paths_outside_the_tool(path: str) -> None:
    with pytest.raises(DomainValidationError, match="Caminho de arquivo gerado"):
        ScaffoldFile(PurePosixPath(path), "")


def test_scaffold_file_accepts_nested_relative_path() -> None:
    assert ScaffoldFile(PurePosixPath("tests/test_main.py"), "").path.parts == ("tests", "test_main.py")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("forensics", "forensics"), ("DFIR", "forensics"), ("OSINT", "recon"), ("Pen Test", "pentest")],
)
def test_category_accepts_official_names_and_synonyms(raw: str, expected: str) -> None:
    assert resolve_scaffold_category(raw).slug == expected


@pytest.mark.parametrize("raw", ["uncategorized", "malware-lab", "", "red-team"])
def test_category_rejects_unknown_values(raw: str) -> None:
    with pytest.raises(DomainValidationError, match="Categoria desconhecida"):
        resolve_scaffold_category(raw)


def test_scaffold_categories_exclude_uncategorized() -> None:
    assert set(SCAFFOLD_CATEGORIES) == {
        "exploitation",
        "malware",
        "pentest",
        "recon",
        "network",
        "forensics",
        "scripts",
        "reports",
    }


@pytest.mark.parametrize(
    ("risk", "expected"),
    [
        (RiskLevel.LOW, HOST_PROFILE_SLUG),
        (RiskLevel.MEDIUM, HOST_PROFILE_SLUG),
        (RiskLevel.HIGH, HOST_PROFILE_SLUG),
        (RiskLevel.CRITICAL, DISPOSABLE_VM_PROFILE_SLUG),
    ],
)
def test_critical_tools_never_get_a_host_profile_suggestion(risk: RiskLevel, expected: str) -> None:
    assert suggested_profile_for(risk) == expected


def test_category_folder_reuses_existing_folder_case_insensitively() -> None:
    recon = SCAFFOLD_CATEGORIES["recon"]

    assert category_folder_for(recon, ["Forensics", "recon", "OSINT"]) == "recon"
    assert category_folder_for(recon, ["Forensics", "OSINT"]) == "OSINT"
    assert category_folder_for(recon, ["Forensics"]) == "Recon"

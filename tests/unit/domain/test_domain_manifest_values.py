from __future__ import annotations

from pathlib import Path

import pytest

from atrox.domain.entities import Tool
from atrox.domain.errors import DomainValidationError
from atrox.domain.services import CATEGORY_ALIASES, DEFAULT_CATEGORIES, canonical_category_slug
from atrox.domain.value_objects import SemanticVersion, ToolIdentifier

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(("raw", "expected"), [("0.1.0", (0, 1, 0)), (" 1.20.3 ", (1, 20, 3)), ("10.0.0", (10, 0, 0))])
def test_semantic_version_parses_three_components(raw: str, expected: tuple[int, int, int]) -> None:
    version = SemanticVersion.parse(raw)

    assert (version.major, version.minor, version.patch) == expected
    assert str(version) == ".".join(str(part) for part in expected)


@pytest.mark.parametrize("raw", ["", "1", "1.0", "1.0.0.0", "v1.0.0", "01.0.0", "1.0.0-rc1", "a.b.c", "1234567.0.0"])
def test_semantic_version_rejects_invalid_text(raw: str) -> None:
    with pytest.raises(DomainValidationError):
        SemanticVersion.parse(raw)


def test_semantic_version_rejects_negative_components() -> None:
    with pytest.raises(DomainValidationError):
        SemanticVersion(1, -1, 0)


def test_semantic_version_orders_numerically() -> None:
    assert SemanticVersion.parse("0.10.0") > SemanticVersion.parse("0.9.9")
    assert SemanticVersion.parse("1.0.0") > SemanticVersion.parse("0.99.99")
    assert SemanticVersion.parse("0.1.0") == SemanticVersion(0, 1, 0)


@pytest.mark.parametrize("raw", ["forensics.hash_identifier", "recon.a", "net2.scan_v2"])
def test_tool_identifier_accepts_namespace_and_name(raw: str) -> None:
    identifier = ToolIdentifier(raw)

    assert str(identifier) == raw
    assert identifier.namespace == raw.partition(".")[0]


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "hash_identifier",
        "Forensics.hash",
        "forensics.hash-identifier",
        "forensics..hash",
        "forensics.hash.extra",
        "1forensics.hash",
        "forensics.hash identifier",
        "forensics." + "x" * 65,
        "../etc.passwd",
    ],
)
def test_tool_identifier_rejects_invalid_format(raw: str) -> None:
    with pytest.raises(DomainValidationError):
        ToolIdentifier(raw)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Forensics", "forensics"),
        ("malware-research", "malware"),
        ("Malware Research", "malware"),
        ("malware_analysis", "malware"),
        ("Exploração", "exploitation"),
        ("Relatórios", "reports"),
        ("OSINT", "recon"),
        ("desconhecida", "desconhecida"),
    ],
)
def test_canonical_category_slug_resolves_aliases(raw: str, expected: str) -> None:
    assert canonical_category_slug(raw) == expected


def test_every_alias_targets_a_default_category() -> None:
    slugs = {category.slug for category in DEFAULT_CATEGORIES}

    assert set(CATEGORY_ALIASES.values()) <= slugs
    assert not set(CATEGORY_ALIASES) & slugs


def test_tool_requires_newer_atrox_only_when_minimum_is_greater() -> None:
    current = SemanticVersion(0, 1, 0)
    base = Path("/opt/tools/x")

    assert not Tool(name="x", root_path=base).requires_newer_atrox(current)
    assert not Tool(name="x", root_path=base, minimum_atrox_version=current).requires_newer_atrox(current)
    assert Tool(name="x", root_path=base, minimum_atrox_version=SemanticVersion(0, 2, 0)).requires_newer_atrox(current)


def test_tool_rejects_overlong_suggested_profile() -> None:
    with pytest.raises(DomainValidationError):
        Tool(name="x", root_path=Path("/opt/tools/x"), suggested_profile="p" * 65)

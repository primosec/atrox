from __future__ import annotations

from pathlib import Path

import pytest

from atrox.application.services.manifest_resolver import ManifestResolver
from atrox.domain.entities import Category, ToolManifest
from atrox.domain.services import DEFAULT_CATEGORIES, DEFAULT_EXECUTION_PROFILES
from atrox.domain.value_objects import OutputFormat, RiskLevel, SemanticVersion, ToolIdentifier
from tests.fakes import make_discovered

pytestmark = pytest.mark.unit

SOURCE = Path("/opt/tools/forensics/hash_identifier")


@pytest.fixture
def resolver() -> ManifestResolver:
    categories = {category.slug: category for category in DEFAULT_CATEGORIES}
    return ManifestResolver(
        categories=categories,
        profiles={profile.slug: profile for profile in DEFAULT_EXECUTION_PROFILES},
        app_version=SemanticVersion(0, 1, 0),
    )


def _category(resolution_category: Category | None) -> str | None:
    return resolution_category.slug if resolution_category else None


def test_resolves_complete_manifest_without_warnings(resolver: ManifestResolver) -> None:
    manifest = ToolManifest(
        tool_id="forensics.hash_identifier",
        category="forensics",
        profile="Host-Safe",
        minimum_atrox_version="0.1.0",
    )

    resolution = resolver.resolve(make_discovered(SOURCE, manifest=manifest))

    assert _category(resolution.category) == "forensics"
    assert resolution.identifier == ToolIdentifier("forensics.hash_identifier")
    assert resolution.suggested_profile == "host-safe"
    assert resolution.minimum_atrox_version == SemanticVersion(0, 1, 0)
    assert resolution.warnings == ()


def test_without_manifest_uses_folder_hint_and_alias(resolver: ManifestResolver) -> None:
    resolution = resolver.resolve(make_discovered(SOURCE, category_hint="Forense"))

    assert _category(resolution.category) == "forensics"
    assert resolution.warnings == ()


def test_category_alias_is_applied_with_warning(resolver: ManifestResolver) -> None:
    manifest = ToolManifest(category="malware-research")

    resolution = resolver.resolve(make_discovered(SOURCE, category_hint="scripts", manifest=manifest))

    assert _category(resolution.category) == "malware"
    assert resolution.warnings == ("Categoria 'malware-research' do manifesto interpretada como malware",)


def test_unknown_category_falls_back_to_folder_with_warning(resolver: ManifestResolver) -> None:
    manifest = ToolManifest(category="pesquisa")

    resolution = resolver.resolve(make_discovered(SOURCE, category_hint="recon", manifest=manifest))

    assert _category(resolution.category) == "recon"
    assert resolution.warnings == (
        "Categoria 'pesquisa' do manifesto não reconhecida; usada a pasta de primeiro nível",
    )


def test_unknown_category_and_folder_fall_back_to_uncategorized(resolver: ManifestResolver) -> None:
    resolution = resolver.resolve(make_discovered(SOURCE, category_hint="misc"))

    assert _category(resolution.category) == "uncategorized"


def test_reader_warnings_are_preserved_first(resolver: ManifestResolver) -> None:
    manifest = ToolManifest(category="pesquisa", warnings=("Seção [atrox] desconhecida no manifesto; ignorada",))

    resolution = resolver.resolve(make_discovered(SOURCE, manifest=manifest))

    assert resolution.warnings[0] == "Seção [atrox] desconhecida no manifesto; ignorada"
    assert len(resolution.warnings) == 2


def test_invalid_identifier_is_dropped_with_warning(resolver: ManifestResolver) -> None:
    resolution = resolver.resolve(make_discovered(SOURCE, manifest=ToolManifest(tool_id="Hash Identifier")))

    assert resolution.identifier is None
    assert resolution.warnings == ("Identificador 'Hash Identifier' inválido; use categoria.nome em minúsculas",)


def test_identifier_prefix_mismatch_is_kept_with_warning(resolver: ManifestResolver) -> None:
    manifest = ToolManifest(tool_id="malware.hash_identifier", category="forensics")

    resolution = resolver.resolve(make_discovered(SOURCE, manifest=manifest))

    assert resolution.identifier == ToolIdentifier("malware.hash_identifier")
    assert resolution.warnings == ("O prefixo do identificador malware.hash_identifier difere da categoria forensics",)


def test_unknown_profile_is_dropped_with_warning(resolver: ManifestResolver) -> None:
    resolution = resolver.resolve(make_discovered(SOURCE, manifest=ToolManifest(profile="root-shell")))

    assert resolution.suggested_profile == ""
    assert resolution.warnings == ("Perfil sugerido 'root-shell' não existe; ignorado",)


def test_invalid_minimum_version_is_dropped_with_warning(resolver: ManifestResolver) -> None:
    resolution = resolver.resolve(make_discovered(SOURCE, manifest=ToolManifest(minimum_atrox_version="1.0")))

    assert resolution.minimum_atrox_version is None
    assert resolution.warnings == ("Versão mínima '1.0' inválida; use o formato MAIOR.MENOR.CORREÇÃO",)


def test_minimum_version_above_installed_is_kept_with_warning(resolver: ManifestResolver) -> None:
    resolution = resolver.resolve(make_discovered(SOURCE, manifest=ToolManifest(minimum_atrox_version="1.0.0")))

    assert resolution.minimum_atrox_version == SemanticVersion(1, 0, 0)
    assert resolution.warnings == ("Requer ATROX 1.0.0 ou superior (instalado: 0.1.0); a execução ficará bloqueada",)


def test_quoted_values_are_sanitized_and_truncated(resolver: ManifestResolver) -> None:
    manifest = ToolManifest(profile="\x1b[31m" + "p" * 80)

    resolution = resolver.resolve(make_discovered(SOURCE, manifest=manifest))

    assert "\x1b" not in resolution.warnings[0]
    assert "..." in resolution.warnings[0]


@pytest.mark.parametrize(
    ("profile", "risk", "conflict"),
    [
        ("host-safe", RiskLevel.CRITICAL, True),
        ("host-safe", RiskLevel.HIGH, False),
        ("malware-analysis-vm", RiskLevel.CRITICAL, False),
        ("", RiskLevel.CRITICAL, False),
    ],
)
def test_profile_conflict_flags_host_profile_for_critical_risk(
    resolver: ManifestResolver, profile: str, risk: RiskLevel, conflict: bool
) -> None:
    assert (resolver.profile_conflict(profile, risk) is not None) is conflict


@pytest.mark.parametrize(("raw", "expected"), [("json", OutputFormat.JSON), (" JSON ", OutputFormat.JSON), ("", None)])
def test_output_format_is_normalized(resolver: ManifestResolver, raw: str, expected: OutputFormat | None) -> None:
    resolution = resolver.resolve(make_discovered(SOURCE, manifest=ToolManifest(output_format=raw)))

    assert resolution.output_format is expected
    assert not any("resultado" in warning for warning in resolution.warnings)


def test_unsupported_output_format_is_ignored_with_warning(resolver: ManifestResolver) -> None:
    resolution = resolver.resolve(make_discovered(SOURCE, manifest=ToolManifest(output_format="xml")))

    assert resolution.output_format is None
    assert "Formato de resultado 'xml' não suportado; use output.format = \"json\"" in resolution.warnings

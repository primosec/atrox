from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from atrox.domain.entities import Category, DiscoveredTool, ExecutionProfile, ToolManifest, ToolParameter
from atrox.domain.errors import DomainValidationError
from atrox.domain.services import UNCATEGORIZED_SLUG, canonical_category_slug, normalize_category_name
from atrox.domain.value_objects import OutputFormat, RiskLevel, SemanticVersion, ToolIdentifier

MAX_QUOTED_LENGTH = 40
EMPTY_MANIFEST = ToolManifest()


@dataclass(frozen=True, slots=True)
class ManifestResolution:
    category: Category | None
    identifier: ToolIdentifier | None = None
    suggested_profile: str = ""
    minimum_atrox_version: SemanticVersion | None = None
    parameters: tuple[ToolParameter, ...] = ()
    output_format: OutputFormat | None = None
    warnings: tuple[str, ...] = ()


class ManifestResolver:
    def __init__(
        self,
        *,
        categories: Mapping[str, Category],
        profiles: Mapping[str, ExecutionProfile],
        app_version: SemanticVersion,
    ) -> None:
        self._categories = categories
        self._profiles = profiles
        self._app_version = app_version

    def resolve(self, discovered: DiscoveredTool) -> ManifestResolution:
        manifest = discovered.manifest or EMPTY_MANIFEST
        warnings = list(manifest.warnings)
        category = self._category(manifest.category, discovered.category_hint, warnings)
        return ManifestResolution(
            category=category,
            identifier=self._identifier(manifest.tool_id, category, warnings),
            suggested_profile=self._suggested_profile(manifest.profile, warnings),
            minimum_atrox_version=self._minimum_version(manifest.minimum_atrox_version, warnings),
            parameters=manifest.parameters,
            output_format=self._output_format(manifest.output_format, warnings),
            warnings=tuple(warnings),
        )

    def profile_conflict(self, suggested_profile: str, risk: RiskLevel) -> str | None:
        profile = self._profiles.get(suggested_profile)
        if profile is None or not profile.runs_on_host or risk is not RiskLevel.CRITICAL:
            return None
        return (
            f"Perfil sugerido {profile.slug} é incompatível com risco crítico: "
            "ferramentas de risco crítico nunca executam no host"
        )

    def _category(self, declared: str, hint: str | None, warnings: list[str]) -> Category | None:
        if declared:
            slug = canonical_category_slug(declared)
            category = self._categories.get(slug)
            if category is not None:
                if slug != normalize_category_name(declared):
                    warnings.append(f"Categoria {_quoted(declared)} do manifesto interpretada como {slug}")
                return category
            warnings.append(
                f"Categoria {_quoted(declared)} do manifesto não reconhecida; usada a pasta de primeiro nível"
            )
        if hint:
            category = self._categories.get(canonical_category_slug(hint))
            if category is not None:
                return category
        return self._categories.get(UNCATEGORIZED_SLUG)

    @staticmethod
    def _identifier(raw: str, category: Category | None, warnings: list[str]) -> ToolIdentifier | None:
        if not raw:
            return None
        try:
            identifier = ToolIdentifier(raw)
        except DomainValidationError:
            warnings.append(f"Identificador {_quoted(raw)} inválido; use categoria.nome em minúsculas")
            return None
        if category is not None and category.slug not in {UNCATEGORIZED_SLUG, identifier.namespace}:
            warnings.append(f"O prefixo do identificador {identifier} difere da categoria {category.slug}")
        return identifier

    def _suggested_profile(self, raw: str, warnings: list[str]) -> str:
        if not raw:
            return ""
        slug = raw.strip().lower()
        if slug in self._profiles:
            return slug
        warnings.append(f"Perfil sugerido {_quoted(raw)} não existe; ignorado")
        return ""

    def _minimum_version(self, raw: str, warnings: list[str]) -> SemanticVersion | None:
        if not raw:
            return None
        try:
            version = SemanticVersion.parse(raw)
        except DomainValidationError:
            warnings.append(f"Versão mínima {_quoted(raw)} inválida; use o formato MAIOR.MENOR.CORREÇÃO")
            return None
        if version > self._app_version:
            warnings.append(
                f"Requer ATROX {version} ou superior (instalado: {self._app_version}); a execução ficará bloqueada"
            )
        return version

    @staticmethod
    def _output_format(raw: str, warnings: list[str]) -> OutputFormat | None:
        if not raw:
            return None
        try:
            return OutputFormat(raw.strip().lower())
        except ValueError:
            warnings.append(f'Formato de resultado {_quoted(raw)} não suportado; use output.format = "json"')
            return None


def _quoted(raw: str) -> str:
    printable = "".join(character if character.isprintable() else "?" for character in raw.strip())
    if len(printable) > MAX_QUOTED_LENGTH:
        printable = printable[: MAX_QUOTED_LENGTH - 3] + "..."
    return f"'{printable}'"

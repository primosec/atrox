from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from atrox.domain.entities import Category, ExecutionProfile, Tool

NO_CATEGORY = "Sem categoria"
NO_PROFILE = "Nenhum"


@dataclass(frozen=True, slots=True)
class ToolRow:
    tool: Tool
    category: str
    profile: str

    @property
    def tool_id(self) -> int:
        return self.tool.id or 0

    @property
    def configuration_label(self) -> str:
        if self.tool.is_configured:
            return "Configurada"
        if self.tool.entrypoint is None:
            return "Sem arquivo de entrada"
        return "Revisão pendente"


@dataclass(frozen=True, slots=True)
class CatalogSnapshot:
    tools: tuple[Tool, ...]
    categories: tuple[Category, ...]
    profiles: tuple[ExecutionProfile, ...]
    tags: tuple[str, ...]

    def rows(self) -> list[ToolRow]:
        categories = {category.id: category.name for category in self.categories}
        profiles = {profile.id: profile.name for profile in self.profiles}
        return [
            ToolRow(
                tool=tool,
                category=categories.get(tool.category_id, NO_CATEGORY),
                profile=profiles.get(tool.execution_profile_id, NO_PROFILE),
            )
            for tool in self.tools
        ]

    def category_ids(self, slugs: frozenset[str]) -> frozenset[int]:
        return frozenset(
            category.id for category in self.categories if category.slug in slugs and category.id is not None
        )


def tool_names(tools: Sequence[Tool]) -> dict[int, str]:
    return {tool.id: tool.name for tool in tools if tool.id is not None}

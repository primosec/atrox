from __future__ import annotations

from typing import TYPE_CHECKING

from atrox.domain.entities import Category, ExecutionProfile
from atrox.domain.errors import EntityNotFoundError
from atrox.domain.ports import ToolQuery

if TYPE_CHECKING:
    from atrox.bootstrap.container import Container

NONE_KEYWORDS = frozenset({"none", "nenhum", "nenhuma"})
TOOL_NAME_LOOKUP_LIMIT = 10_000


def is_none_keyword(value: str) -> bool:
    return value.strip().lower() in NONE_KEYWORDS


def categories_by_id(container: Container) -> dict[int, Category]:
    return {category.id: category for category in container.catalog.categories() if category.id is not None}


def profiles_by_id(container: Container) -> dict[int, ExecutionProfile]:
    return {profile.id: profile for profile in container.catalog.profiles() if profile.id is not None}


def tool_names(container: Container) -> dict[int, str]:
    tools = container.catalog.search(ToolQuery(limit=TOOL_NAME_LOOKUP_LIMIT))
    return {tool.id: tool.name for tool in tools if tool.id is not None}


def category_id_for(container: Container, slug: str | None) -> int | None:
    if slug is None or is_none_keyword(slug):
        return None
    normalized = slug.strip().lower()
    for category in container.catalog.categories():
        if category.slug == normalized:
            return category.id
    raise EntityNotFoundError("Categoria", slug)


def profile_for(container: Container, slug: str) -> ExecutionProfile:
    normalized = slug.strip().lower()
    for profile in container.catalog.profiles():
        if profile.slug == normalized:
            return profile
    raise EntityNotFoundError("Perfil de execução", slug)

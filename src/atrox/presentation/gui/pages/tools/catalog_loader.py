from __future__ import annotations

from atrox.application.services import CatalogService
from atrox.domain.entities import Tool
from atrox.domain.ports import ToolQuery
from atrox.presentation.gui.presenters.tool_rows import CatalogSnapshot

PAGE_SIZE = 1_000
MAX_TOOLS = 50_000


def fetch_all_tools(catalog: CatalogService) -> tuple[Tool, ...]:
    tools: list[Tool] = []
    while len(tools) < MAX_TOOLS:
        page = catalog.search(ToolQuery(limit=PAGE_SIZE, offset=len(tools)))
        tools.extend(page)
        if len(page) < PAGE_SIZE:
            break
    return tuple(tools)


def load_catalog(catalog: CatalogService) -> CatalogSnapshot:
    return CatalogSnapshot(
        tools=fetch_all_tools(catalog),
        categories=tuple(catalog.categories()),
        profiles=tuple(catalog.profiles()),
        tags=tuple(catalog.tags()),
    )

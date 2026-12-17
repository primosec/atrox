from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from atrox.domain.entities import Category
from atrox.domain.errors import DomainValidationError
from atrox.infrastructure.persistence.connection import Connection
from atrox.infrastructure.persistence.sql import Row, SqlExecutor

ENTITY_NAME = "Categoria"


class SqliteCategoryRepository:
    def __init__(self, connection: Connection) -> None:
        self._sql = SqlExecutor(connection, ENTITY_NAME)

    def get(self, category_id: int) -> Category | None:
        row = self._sql.fetch_one("SELECT * FROM tool_categories WHERE id = ?", (category_id,))
        return None if row is None else _category_from_row(row)

    def get_by_slug(self, slug: str) -> Category | None:
        row = self._sql.fetch_one("SELECT * FROM tool_categories WHERE slug = ?", (slug,))
        return None if row is None else _category_from_row(row)

    def list(self) -> Sequence[Category]:
        rows = self._sql.fetch_all("SELECT * FROM tool_categories ORDER BY name COLLATE NOCASE, id")
        return [_category_from_row(row) for row in rows]

    def add(self, category: Category) -> Category:
        if category.id is not None:
            raise DomainValidationError("Categoria nova não pode ter identificador definido")
        category_id = self._sql.insert(
            "INSERT INTO tool_categories (slug, name, description) VALUES (?, ?, ?)",
            (category.slug, category.name, category.description),
            identifier=category.slug,
        )
        return replace(category, id=category_id)


def _category_from_row(row: Row) -> Category:
    return Category(
        id=int(row["id"]),
        slug=str(row["slug"]),
        name=str(row["name"]),
        description=str(row["description"]),
    )

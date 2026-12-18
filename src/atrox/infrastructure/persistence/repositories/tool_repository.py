from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from atrox.domain.entities import Tool, normalize_tags
from atrox.domain.errors import DomainValidationError, EntityNotFoundError
from atrox.domain.ports import ToolQuery
from atrox.domain.value_objects import Language, OutputFormat, RiskLevel, SemanticVersion, ToolIdentifier
from atrox.infrastructure.persistence.columns import (
    clamp_offset,
    clamp_page_size,
    decode_bool,
    decode_optional_datetime,
    decode_optional_hash,
    decode_optional_path,
    decode_optional_pure_path,
    encode_bool,
    encode_optional_datetime,
    encode_optional_hash,
    encode_optional_path,
)
from atrox.infrastructure.persistence.connection import Connection
from atrox.infrastructure.persistence.parameter_codec import decode_parameters, encode_parameters
from atrox.infrastructure.persistence.sql import Row, SqlExecutor

ENTITY_NAME = "Ferramenta"
LIKE_ESCAPE_CHARACTER = "\\"

_SELECT_TOOLS = """
    SELECT
        t.*,
        (
            SELECT json_group_array(g.name)
            FROM tool_tag_map m
            JOIN tool_tags g ON g.id = m.tag_id
            WHERE m.tool_id = t.id
        ) AS tags_json
    FROM tools t
"""

_ORDERING = " ORDER BY t.favorite DESC, t.name COLLATE NOCASE ASC, t.id ASC"

_SEARCH_FILTER = """
    WHERE (:category_id IS NULL OR t.category_id = :category_id)
      AND (:language IS NULL OR t.language = :language)
      AND (:risk_level IS NULL OR t.risk_level = :risk_level)
      AND (:favorites_only = 0 OR t.favorite = 1)
      AND (:enabled_only = 0 OR t.enabled = 1)
      AND (
          :tag IS NULL OR EXISTS (
              SELECT 1 FROM tool_tag_map m JOIN tool_tags g ON g.id = m.tag_id
              WHERE m.tool_id = t.id AND g.name = :tag
          )
      )
      AND (
          :pattern IS NULL
          OR atrox_casefold(t.name) LIKE :pattern ESCAPE '\\'
          OR atrox_casefold(t.description) LIKE :pattern ESCAPE '\\'
          OR atrox_casefold(coalesce(t.manifest_id, '')) LIKE :pattern ESCAPE '\\'
          OR EXISTS (
              SELECT 1 FROM tool_tag_map m JOIN tool_tags g ON g.id = m.tag_id
              WHERE m.tool_id = t.id AND g.name LIKE :pattern ESCAPE '\\'
          )
      )
"""

_SEARCH_TOOLS = _SELECT_TOOLS + _SEARCH_FILTER + _ORDERING + " LIMIT :limit OFFSET :offset"
_GET_TOOL = _SELECT_TOOLS + " WHERE t.id = ?"
_FIND_BY_SOURCE = _SELECT_TOOLS + " WHERE t.source_path = ?"
_FIND_BY_MANIFEST_ID = _SELECT_TOOLS + " WHERE t.manifest_id = ?"
_LIST_TOOLS = _SELECT_TOOLS + _ORDERING

_INSERT_TOOL = """
    INSERT INTO tools (
        name, description, category_id, root_path, source_path, entrypoint, language, version, content_hash,
        risk_level, execution_profile_id, enabled, favorite, notes, created_at, updated_at, last_scanned_at,
        manifest_id, suggested_profile, minimum_atrox_version, parameters, profile_approved_at, output_format
    ) VALUES (
        :name, :description, :category_id, :root_path, :source_path, :entrypoint, :language, :version,
        :content_hash, :risk_level, :execution_profile_id, :enabled, :favorite, :notes, :created_at,
        :updated_at, :last_scanned_at, :manifest_id, :suggested_profile, :minimum_atrox_version,
        :parameters, :profile_approved_at, :output_format
    )
"""

_UPDATE_TOOL = """
    UPDATE tools SET
        name = :name, description = :description, category_id = :category_id, root_path = :root_path,
        source_path = :source_path, entrypoint = :entrypoint, language = :language, version = :version,
        content_hash = :content_hash, risk_level = :risk_level, execution_profile_id = :execution_profile_id,
        enabled = :enabled, favorite = :favorite, notes = :notes, created_at = :created_at,
        updated_at = :updated_at, last_scanned_at = :last_scanned_at, manifest_id = :manifest_id,
        suggested_profile = :suggested_profile, minimum_atrox_version = :minimum_atrox_version,
        parameters = :parameters, profile_approved_at = :profile_approved_at, output_format = :output_format
    WHERE id = :id
"""

_DELETE_TAG_LINKS = "DELETE FROM tool_tag_map WHERE tool_id = ?"
_INSERT_TAG = "INSERT INTO tool_tags (name) VALUES (?) ON CONFLICT (name) DO NOTHING"
_LINK_TAG = "INSERT INTO tool_tag_map (tool_id, tag_id) SELECT ?, id FROM tool_tags WHERE name = ?"
_DELETE_ORPHAN_TAGS = """
    DELETE FROM tool_tags
    WHERE NOT EXISTS (SELECT 1 FROM tool_tag_map m WHERE m.tag_id = tool_tags.id)
"""
_LIST_TAGS = """
    SELECT DISTINCT g.name AS name
    FROM tool_tags g
    JOIN tool_tag_map m ON m.tag_id = g.id
    ORDER BY g.name
"""


class SqliteToolRepository:
    def __init__(self, connection: Connection) -> None:
        self._sql = SqlExecutor(connection, ENTITY_NAME)

    def get(self, tool_id: int) -> Tool | None:
        row = self._sql.fetch_one(_GET_TOOL, (tool_id,))
        return None if row is None else _tool_from_row(row)

    def find_by_source(self, source_path: Path) -> Tool | None:
        row = self._sql.fetch_one(_FIND_BY_SOURCE, (str(source_path),))
        return None if row is None else _tool_from_row(row)

    def find_by_manifest_id(self, manifest_id: ToolIdentifier) -> Tool | None:
        row = self._sql.fetch_one(_FIND_BY_MANIFEST_ID, (manifest_id.value,))
        return None if row is None else _tool_from_row(row)

    def search(self, query: ToolQuery) -> Sequence[Tool]:
        return [_tool_from_row(row) for row in self._sql.fetch_all(_SEARCH_TOOLS, _search_parameters(query))]

    def list_all(self) -> Sequence[Tool]:
        return [_tool_from_row(row) for row in self._sql.fetch_all(_LIST_TOOLS)]

    def count(self) -> int:
        return int(self._sql.fetch_scalar("SELECT count(*) FROM tools"))

    def count_by_category(self) -> Sequence[tuple[int | None, int]]:
        rows = self._sql.fetch_all(
            "SELECT category_id, count(*) AS total FROM tools GROUP BY category_id ORDER BY total DESC, category_id"
        )
        return [(row["category_id"], int(row["total"])) for row in rows]

    def add(self, tool: Tool) -> Tool:
        if tool.id is not None:
            raise DomainValidationError("Ferramenta nova não pode ter identificador definido")
        normalized = replace(tool, tags=normalize_tags(tool.tags))
        tool_id = self._sql.insert(_INSERT_TOOL, _tool_parameters(normalized), identifier=_identity(normalized))
        self._replace_tags(tool_id, normalized.tags)
        return replace(normalized, id=tool_id)

    def update(self, tool: Tool) -> Tool:
        if tool.id is None:
            raise DomainValidationError("Ferramenta sem identificador não pode ser atualizada")
        normalized = replace(tool, tags=normalize_tags(tool.tags))
        parameters = {**_tool_parameters(normalized), "id": tool.id}
        if self._sql.execute(_UPDATE_TOOL, parameters, identifier=_identity(normalized)) == 0:
            raise EntityNotFoundError(ENTITY_NAME, tool.id)
        self._replace_tags(tool.id, normalized.tags)
        return normalized

    def delete(self, tool_id: int) -> None:
        if self._sql.execute("DELETE FROM tools WHERE id = ?", (tool_id,)) == 0:
            raise EntityNotFoundError(ENTITY_NAME, tool_id)
        self._sql.execute(_DELETE_ORPHAN_TAGS)

    def list_tags(self) -> Sequence[str]:
        return [str(row["name"]) for row in self._sql.fetch_all(_LIST_TAGS)]

    def _replace_tags(self, tool_id: int, tags: frozenset[str]) -> None:
        self._sql.execute(_DELETE_TAG_LINKS, (tool_id,))
        for tag in sorted(tags):
            self._sql.execute(_INSERT_TAG, (tag,))
            self._sql.execute(_LINK_TAG, (tool_id, tag))
        self._sql.execute(_DELETE_ORPHAN_TAGS)


def _identity(tool: Tool) -> str:
    return str(tool.source_path or tool.name)


def _search_parameters(query: ToolQuery) -> dict[str, object]:
    text = query.text.strip()
    return {
        "category_id": query.category_id,
        "language": query.language.value if query.language else None,
        "risk_level": query.risk_level.value if query.risk_level else None,
        "favorites_only": encode_bool(query.favorites_only),
        "enabled_only": encode_bool(query.enabled_only),
        "tag": query.tag.strip().lower() if query.tag and query.tag.strip() else None,
        "pattern": _contains_pattern(text) if text else None,
        "limit": clamp_page_size(query.limit),
        "offset": clamp_offset(query.offset),
    }


def _contains_pattern(text: str) -> str:
    escaped = (
        text.casefold()
        .replace(LIKE_ESCAPE_CHARACTER, LIKE_ESCAPE_CHARACTER * 2)
        .replace("%", LIKE_ESCAPE_CHARACTER + "%")
        .replace("_", LIKE_ESCAPE_CHARACTER + "_")
    )
    return f"%{escaped}%"


def _tool_parameters(tool: Tool) -> dict[str, object]:
    return {
        "name": tool.name,
        "description": tool.description,
        "category_id": tool.category_id,
        "root_path": str(tool.root_path),
        "source_path": encode_optional_path(tool.source_path),
        "entrypoint": encode_optional_path(tool.entrypoint),
        "language": tool.language.value,
        "version": tool.version,
        "content_hash": encode_optional_hash(tool.content_hash),
        "risk_level": tool.risk_level.value,
        "execution_profile_id": tool.execution_profile_id,
        "enabled": encode_bool(tool.enabled),
        "favorite": encode_bool(tool.favorite),
        "notes": tool.notes,
        "created_at": encode_optional_datetime(tool.created_at),
        "updated_at": encode_optional_datetime(tool.updated_at),
        "last_scanned_at": encode_optional_datetime(tool.last_scanned_at),
        "manifest_id": tool.manifest_id.value if tool.manifest_id else None,
        "suggested_profile": tool.suggested_profile,
        "minimum_atrox_version": str(tool.minimum_atrox_version) if tool.minimum_atrox_version else "",
        "parameters": encode_parameters(tool.parameters),
        "profile_approved_at": encode_optional_datetime(tool.profile_approved_at),
        "output_format": tool.output_format.value if tool.output_format else "",
    }


def _tool_from_row(row: Row) -> Tool:
    return Tool(
        id=int(row["id"]),
        name=str(row["name"]),
        description=str(row["description"]),
        category_id=row["category_id"],
        root_path=Path(row["root_path"]),
        source_path=decode_optional_path(row["source_path"]),
        entrypoint=decode_optional_pure_path(row["entrypoint"]),
        language=Language(row["language"]),
        version=str(row["version"]),
        content_hash=decode_optional_hash(row["content_hash"]),
        risk_level=RiskLevel(row["risk_level"]),
        execution_profile_id=row["execution_profile_id"],
        enabled=decode_bool(row["enabled"]),
        favorite=decode_bool(row["favorite"]),
        notes=str(row["notes"]),
        tags=frozenset(str(tag) for tag in json.loads(row["tags_json"] or "[]")),
        created_at=decode_optional_datetime(row["created_at"]),
        updated_at=decode_optional_datetime(row["updated_at"]),
        last_scanned_at=decode_optional_datetime(row["last_scanned_at"]),
        manifest_id=ToolIdentifier(row["manifest_id"]) if row["manifest_id"] else None,
        suggested_profile=str(row["suggested_profile"]),
        minimum_atrox_version=(
            SemanticVersion.parse(row["minimum_atrox_version"]) if row["minimum_atrox_version"] else None
        ),
        parameters=decode_parameters(row["parameters"]),
        output_format=OutputFormat(row["output_format"]) if row["output_format"] else None,
        profile_approved_at=(
            decode_optional_datetime(row["profile_approved_at"]) if row["execution_profile_id"] is not None else None
        ),
    )

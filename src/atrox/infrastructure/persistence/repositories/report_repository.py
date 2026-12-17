from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from atrox.domain.entities import ReportReference
from atrox.domain.errors import DomainValidationError
from atrox.infrastructure.persistence.columns import (
    clamp_page_size,
    decode_datetime,
    decode_optional_hash,
    encode_datetime,
    encode_optional_hash,
)
from atrox.infrastructure.persistence.connection import Connection
from atrox.infrastructure.persistence.sql import Row, SqlExecutor

ENTITY_NAME = "Relatório"

_INSERT_REPORT = """
    INSERT INTO report_index (title, path, created_at, content_hash, tool_id, execution_id, scope, environment)
    VALUES (:title, :path, :created_at, :content_hash, :tool_id, :execution_id, :scope, :environment)
"""


class SqliteReportRepository:
    def __init__(self, connection: Connection) -> None:
        self._sql = SqlExecutor(connection, ENTITY_NAME)

    def get(self, report_id: int) -> ReportReference | None:
        row = self._sql.fetch_one("SELECT * FROM report_index WHERE id = ?", (report_id,))
        return None if row is None else _report_from_row(row)

    def add(self, report: ReportReference) -> ReportReference:
        if report.id is not None:
            raise DomainValidationError("Relatório novo não pode ter identificador definido")
        report_id = self._sql.insert(_INSERT_REPORT, _report_parameters(report), identifier=report.path)
        return replace(report, id=report_id)

    def recent(self, limit: int) -> Sequence[ReportReference]:
        rows = self._sql.fetch_all(
            "SELECT * FROM report_index ORDER BY created_at DESC, id DESC LIMIT ?",
            (clamp_page_size(limit),),
        )
        return [_report_from_row(row) for row in rows]


def _report_parameters(report: ReportReference) -> dict[str, object]:
    return {
        "title": report.title,
        "path": str(report.path),
        "created_at": encode_datetime(report.created_at),
        "content_hash": encode_optional_hash(report.content_hash),
        "tool_id": report.tool_id,
        "execution_id": report.execution_id,
        "scope": report.scope,
        "environment": report.environment,
    }


def _report_from_row(row: Row) -> ReportReference:
    return ReportReference(
        id=int(row["id"]),
        title=str(row["title"]),
        path=Path(row["path"]),
        created_at=decode_datetime(row["created_at"]),
        content_hash=decode_optional_hash(row["content_hash"]),
        tool_id=row["tool_id"],
        execution_id=row["execution_id"],
        scope=str(row["scope"]),
        environment=str(row["environment"]),
    )

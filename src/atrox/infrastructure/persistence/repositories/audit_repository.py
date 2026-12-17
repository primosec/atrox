from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from atrox.domain.entities import AuditEvent
from atrox.domain.errors import DomainValidationError
from atrox.domain.value_objects import AuditEventType
from atrox.infrastructure.persistence.columns import (
    clamp_page_size,
    decode_datetime,
    decode_text_mapping,
    encode_datetime,
    encode_text_mapping,
)
from atrox.infrastructure.persistence.connection import Connection
from atrox.infrastructure.persistence.sql import Row, SqlExecutor

ENTITY_NAME = "Evento de auditoria"


class SqliteAuditRepository:
    def __init__(self, connection: Connection) -> None:
        self._sql = SqlExecutor(connection, ENTITY_NAME)

    def add(self, event: AuditEvent) -> AuditEvent:
        if event.id is not None:
            raise DomainValidationError("Evento de auditoria novo não pode ter identificador definido")
        event_id = self._sql.insert(
            "INSERT INTO audit_events (event_type, occurred_at, message, details) VALUES (?, ?, ?, ?)",
            (
                event.event_type.value,
                encode_datetime(event.occurred_at),
                event.message,
                encode_text_mapping(event.details),
            ),
        )
        return replace(event, id=event_id)

    def recent(self, limit: int) -> Sequence[AuditEvent]:
        rows = self._sql.fetch_all(
            "SELECT * FROM audit_events ORDER BY occurred_at DESC, id DESC LIMIT ?",
            (clamp_page_size(limit),),
        )
        return [_event_from_row(row) for row in rows]


def _event_from_row(row: Row) -> AuditEvent:
    return AuditEvent(
        id=int(row["id"]),
        event_type=AuditEventType(row["event_type"]),
        occurred_at=decode_datetime(row["occurred_at"]),
        message=str(row["message"]),
        details=decode_text_mapping(row["details"]),
    )

from __future__ import annotations

from collections.abc import Mapping

from atrox.domain.entities import AuditEvent, ExecutionRecord
from atrox.presentation.gui.models.record_table_model import Column
from atrox.presentation.gui.presenters.formatting import (
    format_datetime,
    format_details,
    format_duration,
    timestamp_key,
)
from atrox.presentation.gui.presenters.labels import AUDIT_LABELS, STATUS_LABELS
from atrox.presentation.gui.theme import status_level


def _exit_code(record: ExecutionRecord) -> str:
    return "" if record.exit_code is None else str(record.exit_code)


def execution_columns(tool_names: Mapping[int, str]) -> tuple[Column[ExecutionRecord], ...]:
    return (
        Column("ID", lambda record: str(record.id or ""), lambda record: record.id or 0),
        Column("Ferramenta", lambda record: tool_names.get(record.tool_id, f"Ferramenta {record.tool_id}")),
        Column(
            "Status",
            lambda record: STATUS_LABELS[record.status],
            level=lambda record: status_level(record.status),
        ),
        Column(
            "Início",
            lambda record: format_datetime(record.started_at),
            lambda record: timestamp_key(record.started_at),
        ),
        Column(
            "Fim",
            lambda record: format_datetime(record.finished_at, ""),
            lambda record: timestamp_key(record.finished_at),
        ),
        Column(
            "Duração",
            lambda record: format_duration(record.duration_seconds),
            lambda record: record.duration_seconds or 0.0,
        ),
        Column("Código de saída", _exit_code, lambda record: record.exit_code or 0),
        Column("Comando", lambda record: record.command_summary, monospace=True),
        Column("Log", lambda record: str(record.log_path or ""), monospace=True),
    )


AUDIT_COLUMNS: tuple[Column[AuditEvent], ...] = (
    Column(
        "Data",
        lambda event: format_datetime(event.occurred_at),
        lambda event: timestamp_key(event.occurred_at),
    ),
    Column("Evento", lambda event: AUDIT_LABELS.get(event.event_type, event.event_type.value)),
    Column("Mensagem", lambda event: event.message),
    Column("Detalhes", lambda event: format_details(event.details), monospace=True),
)

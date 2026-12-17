from __future__ import annotations

from collections.abc import Sequence

from atrox.application.dto import DashboardSnapshot, DatabaseStatus
from atrox.domain.entities import AuditEvent, ExecutionRecord, ReportReference
from atrox.domain.value_objects import DatabaseEncryption
from atrox.presentation.gui.presenters.formatting import format_bytes, format_datetime
from atrox.presentation.gui.presenters.key_value import KeyValue
from atrox.presentation.gui.presenters.labels import AUDIT_LABELS, ENCRYPTION_LABELS, STATUS_LABELS
from atrox.presentation.gui.theme import Level, status_level
from atrox.presentation.gui.widgets.list_card import ListEntry


def execution_entries(records: Sequence[ExecutionRecord]) -> list[ListEntry]:
    return [
        (
            f"#{record.id}  {STATUS_LABELS[record.status]}  {format_datetime(record.started_at)}  "
            f"{record.command_summary}",
            status_level(record.status),
        )
        for record in records
    ]


def audit_entries(events: Sequence[AuditEvent]) -> list[ListEntry]:
    return [
        (
            f"{format_datetime(event.occurred_at)}  {AUDIT_LABELS.get(event.event_type, event.event_type.value)}: "
            f"{event.message}",
            None,
        )
        for event in events
    ]


def report_entries(reports: Sequence[ReportReference]) -> list[ListEntry]:
    return [(f"{format_datetime(report.created_at)}  {report.title}", None) for report in reports]


def warning_entries(snapshot: DashboardSnapshot) -> list[ListEntry]:
    return [(warning, Level.WARNING) for warning in snapshot.warnings]


def database_rows(status: DatabaseStatus) -> list[KeyValue]:
    encrypted = status.info.encryption is DatabaseEncryption.SQLCIPHER
    return [
        KeyValue("Arquivo", str(status.info.path), monospace=True),
        KeyValue(
            "Criptografia",
            ENCRYPTION_LABELS[status.info.encryption],
            level=Level.SUCCESS if encrypted else Level.WARNING,
        ),
        KeyValue("Tamanho", format_bytes(status.info.size_bytes)),
        KeyValue("Versão do esquema", str(status.info.schema_version)),
        KeyValue(
            "Integridade",
            "Verificada" if status.integrity_ok else "Falha na verificação",
            level=Level.SUCCESS if status.integrity_ok else Level.CRITICAL,
        ),
        KeyValue(
            "Último backup",
            format_datetime(status.last_backup_at),
            level=Level.NEUTRAL if status.last_backup_at else Level.WARNING,
        ),
    ]


def backup_summary(status: DatabaseStatus) -> tuple[str, Level]:
    if status.last_backup_at is None:
        return "Nunca", Level.WARNING
    return status.last_backup_at.astimezone().strftime("%d/%m/%Y"), Level.SUCCESS

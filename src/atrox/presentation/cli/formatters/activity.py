from __future__ import annotations

from collections.abc import Sequence

from rich.table import Table

from atrox.domain.entities import AuditEvent
from atrox.presentation.cli.formatters.common import build_table, format_datetime, plain


def audit_table(events: Sequence[AuditEvent], *, title: str = "Auditoria") -> Table:
    table = build_table("Data", "Evento", "Mensagem", "Detalhes", title=title)
    for event in events:
        details = "; ".join(f"{key}={value}" for key, value in sorted(event.details.items()))
        table.add_row(
            format_datetime(event.occurred_at),
            plain(event.event_type.value, style="accent"),
            plain(event.message),
            plain(details, style="muted"),
        )
    return table

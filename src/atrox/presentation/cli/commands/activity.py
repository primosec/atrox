from __future__ import annotations

from typing import Annotated

import typer

from atrox.presentation.cli.commands.lookups import profiles_by_id, tool_names
from atrox.presentation.cli.console import console, print_muted
from atrox.presentation.cli.context import authenticated
from atrox.presentation.cli.formatters.activity import audit_table
from atrox.presentation.cli.formatters.executions import executions_table

DEFAULT_HISTORY_LIMIT = 50
DEFAULT_AUDIT_LIMIT = 50


def register(root: typer.Typer) -> None:
    root.command("history", help="Histórico de execuções.")(history)
    root.command("audit", help="Eventos recentes de auditoria.")(audit)


def history(
    ctx: typer.Context,
    limit: Annotated[int, typer.Option("--limit", "-n", min=1, max=1_000, help="Quantidade de registros.")] = (
        DEFAULT_HISTORY_LIMIT
    ),
    details: Annotated[bool, typer.Option("--details", "-d", help="Inclui comando e caminho do log.")] = False,
) -> None:
    container = authenticated(ctx)
    records = container.executions.history(limit)
    if not records:
        print_muted("Nenhuma execução registrada.")
        return
    table = executions_table(records, tool_names(container), profiles_by_id(container), detailed=details)
    console.print(table)


def audit(
    ctx: typer.Context,
    limit: Annotated[int, typer.Option("--limit", "-n", min=1, max=1_000, help="Quantidade de eventos.")] = (
        DEFAULT_AUDIT_LIMIT
    ),
) -> None:
    events = authenticated(ctx).audit.recent(limit)
    if not events:
        print_muted("Nenhum evento de auditoria registrado.")
        return
    console.print(audit_table(events))

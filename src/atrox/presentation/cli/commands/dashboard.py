from __future__ import annotations

import typer

from atrox.presentation.cli.commands.lookups import profiles_by_id, tool_names
from atrox.presentation.cli.console import console
from atrox.presentation.cli.context import authenticated
from atrox.presentation.cli.formatters.dashboard import dashboard_views


def register(root: typer.Typer) -> None:
    root.command("dashboard", help="Resumo do catálogo, execuções, alertas e estado do banco.")(dashboard)


def dashboard(ctx: typer.Context) -> None:
    container = authenticated(ctx)
    snapshot = container.dashboard.snapshot()
    for view in dashboard_views(snapshot, tool_names(container), profiles_by_id(container)):
        console.print(view)

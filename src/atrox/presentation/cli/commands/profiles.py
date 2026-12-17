from __future__ import annotations

import typer

from atrox.presentation.cli.console import console
from atrox.presentation.cli.context import authenticated
from atrox.presentation.cli.formatters.tools import profiles_table

group = typer.Typer(name="profiles", help="Consulta os perfis de execução.", no_args_is_help=True)


def register(root: typer.Typer) -> None:
    root.add_typer(group)


@group.command("list", help="Lista os perfis de execução e a disponibilidade de cada um.")
def list_profiles(ctx: typer.Context) -> None:
    console.print(profiles_table(authenticated(ctx).catalog.profiles()))

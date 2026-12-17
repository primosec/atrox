from __future__ import annotations

from typing import Annotated

import typer

from atrox.presentation.cli.console import console, print_muted, print_success
from atrox.presentation.cli.context import authenticated
from atrox.presentation.cli.formatters.system import settings_table
from atrox.presentation.cli.settings_editor import apply_setting, format_setting, setting_items

group = typer.Typer(name="config", help="Consulta e altera as configurações do ATROX.", no_args_is_help=True)


def register(root: typer.Typer) -> None:
    root.add_typer(group)


@group.command("show", help="Exibe todas as configurações no formato seção.chave.")
def show_settings(ctx: typer.Context) -> None:
    console.print(settings_table(authenticated(ctx).settings.current()))


@group.command("set", help="Altera uma configuração. Listas usam vírgulas; booleanos aceitam true ou false.")
def set_setting(
    ctx: typer.Context,
    key: Annotated[str, typer.Argument(help="Chave no formato seção.chave, por exemplo security.idle_lock_minutes.")],
    value: Annotated[str, typer.Argument(help="Novo valor.")],
) -> None:
    container = authenticated(ctx)
    updated = container.settings.update(apply_setting(container.settings.current(), key, value))
    current = dict(setting_items(updated))
    print_success(f"{key.strip()} = {format_setting(current[key.strip()])}")
    print_muted("Algumas alterações, como as de logging, passam a valer na próxima inicialização.")

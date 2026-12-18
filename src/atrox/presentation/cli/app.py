from __future__ import annotations

import sys
from collections.abc import Sequence
from types import ModuleType

import typer
from typer.main import get_command

from atrox.presentation.cli.commands import (
    activity,
    auth,
    backup,
    config,
    dashboard,
    directories,
    labs,
    profiles,
    reports,
    run,
    scaffold,
    scan,
    system,
    tools,
)
from atrox.presentation.cli.context import CliState
from atrox.presentation.cli.group import GuardedGroup
from atrox.presentation.cli.interactive import PROG_NAME, InteractiveConsole
from atrox.presentation.cli.localization import apply_help_localization

APP_HELP = (
    "ATROX: central local de operações de Cybersecurity. Sem argumentos, abre o console interativo "
    "que autentica uma única vez por sessão."
)

COMMAND_MODULES: tuple[ModuleType, ...] = (
    auth,
    system,
    dashboard,
    directories,
    scan,
    tools,
    scaffold,
    profiles,
    run,
    activity,
    labs,
    reports,
    backup,
    config,
)


def create_app() -> typer.Typer:
    application = typer.Typer(
        name=PROG_NAME,
        cls=GuardedGroup,
        help=APP_HELP,
        no_args_is_help=True,
        add_completion=False,
        pretty_exceptions_enable=False,
        rich_markup_mode="rich",
        context_settings={"help_option_names": ["-h", "--help"]},
    )
    application.callback()(prepare_state)
    for module in COMMAND_MODULES:
        module.register(application)
    return application


def prepare_state(ctx: typer.Context) -> None:
    if isinstance(ctx.obj, CliState):
        return
    state = CliState()
    ctx.obj = state
    ctx.call_on_close(state.shutdown)


def root_command(application: typer.Typer) -> GuardedGroup:
    command = get_command(application)
    if not isinstance(command, GuardedGroup):
        raise TypeError("O comando raiz do ATROX deve usar GuardedGroup")
    return command


def main(argv: Sequence[str] | None = None) -> None:
    arguments = list(sys.argv[1:] if argv is None else argv)
    state = CliState(interactive=not arguments)
    command = root_command(app)
    try:
        if arguments:
            command.main(args=arguments, prog_name=PROG_NAME, obj=state)
        else:
            raise SystemExit(InteractiveConsole(state, command).run())
    finally:
        state.shutdown()


apply_help_localization()
app = create_app()

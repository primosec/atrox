from __future__ import annotations

import importlib
import platform
from typing import TYPE_CHECKING

import typer
from rich.text import Text

from atrox import APP_NAME, __version__
from atrox.domain.errors import AtroxError
from atrox.presentation.cli.console import console, print_info, print_warning
from atrox.presentation.cli.context import container_of
from atrox.presentation.cli.diagnostics import collect_diagnostics, gui_toolkit_available
from atrox.presentation.cli.errors import ExitCode
from atrox.presentation.cli.formatters.system import diagnostics_views

if TYPE_CHECKING:
    from atrox.bootstrap.container import Container

GUI_MODULE = "atrox.presentation.gui.app"
GUI_INSTALL_HINT = "Instale o extra gráfico com: pip install 'atrox[gui]' ou execute novamente o instalador (run)."


def register(root: typer.Typer) -> None:
    root.command("version", help="Exibe a versão do ATROX e do Python.")(version)
    root.command("doctor", help="Diagnostica o ambiente sem exigir autenticação.")(doctor)
    root.command("gui", help="Abre o aplicativo desktop, se a interface gráfica estiver instalada.")(gui)


def version() -> None:
    console.print(Text(f"{APP_NAME} {__version__}", style="title"))
    console.print(Text(f"Python {platform.python_version()} ({platform.python_implementation()})", style="muted"))


def doctor(ctx: typer.Context) -> None:
    container, problems = _try_container(ctx)
    for view in diagnostics_views(collect_diagnostics(container, problems)):
        console.print(view)


def gui() -> None:
    if not gui_toolkit_available():
        print_warning("A interface gráfica não está instalada neste ambiente (PySide6 ausente).")
        print_info(GUI_INSTALL_HINT)
        raise typer.Exit(ExitCode.FAILURE)
    module = importlib.import_module(GUI_MODULE)
    try:
        exit_code = module.main()
    except SystemExit as signal:
        exit_code = signal.code
    raise typer.Exit(exit_code if isinstance(exit_code, int) else ExitCode.SUCCESS)


def _try_container(ctx: typer.Context) -> tuple[Container | None, tuple[str, ...]]:
    try:
        return container_of(ctx), ()
    except AtroxError as error:
        return None, (f"Não foi possível carregar a configuração do ATROX: {error}",)
    except ImportError as error:
        return None, (f"Componente do ATROX indisponível: {error.name or error}",)

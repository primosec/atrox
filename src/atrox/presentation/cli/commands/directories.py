from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from atrox.presentation.cli.console import console, print_muted, print_success
from atrox.presentation.cli.context import authenticated
from atrox.presentation.cli.errors import CANCELLED, report
from atrox.presentation.cli.formatters.catalog import directories_table
from atrox.presentation.cli.prompts import confirm

group = typer.Typer(name="dirs", help="Gerencia os diretórios monitorados pelo scanner.", no_args_is_help=True)


def register(root: typer.Typer) -> None:
    root.add_typer(group)


@group.command("list", help="Lista os diretórios monitorados.")
def list_directories(ctx: typer.Context) -> None:
    directories = authenticated(ctx).scanner.directories()
    if not directories:
        print_muted("Nenhum diretório monitorado. Use 'atrox dirs add <caminho>'.")
        return
    console.print(directories_table(directories))


@group.command("add", help="Adiciona um diretório para varredura. Nada é executado durante a varredura.")
def add_directory(
    ctx: typer.Context,
    path: Annotated[Path, typer.Argument(help="Caminho do diretório de ferramentas.")],
) -> None:
    directory = authenticated(ctx).scanner.add_directory(path.expanduser())
    print_success(f"Diretório adicionado (ID {directory.id}): {directory.path}")
    print_muted("Execute 'atrox scan' para indexar as ferramentas.")


@group.command("remove", help="Remove um diretório monitorado. As ferramentas já catalogadas são mantidas.")
def remove_directory(
    ctx: typer.Context,
    directory_id: Annotated[int, typer.Argument(help="ID do diretório.")],
) -> None:
    container = authenticated(ctx)
    if not confirm(f"Remover o diretório monitorado {directory_id}?"):
        raise typer.Exit(report(CANCELLED))
    container.scanner.remove_directory(directory_id)
    print_success(f"Diretório {directory_id} removido.")

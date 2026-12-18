from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from atrox.application.dto import ScaffoldRequest
from atrox.domain.services import SCAFFOLD_CATEGORIES
from atrox.presentation.cli.console import console
from atrox.presentation.cli.context import authenticated
from atrox.presentation.cli.formatters.scaffold import scaffold_view

COMMAND_HELP = (
    "Gera a estrutura de uma nova ferramenta no padrão do ATROX: manifesto, main.py, README, CHANGELOG, "
    "pyproject.toml e testes. Somente cria arquivos locais; nada é executado nem instalado."
)
CATEGORY_HELP = f"Categoria da ferramenta: {', '.join(SCAFFOLD_CATEGORIES)}."
NAME_HELP = "Nome da pasta da ferramenta: minúsculas, dígitos, '-' ou '_'. Exemplo: hash_identifier."


def register(root: typer.Typer) -> None:
    root.command("new-tool", help=COMMAND_HELP)(new_tool)


def new_tool(
    ctx: typer.Context,
    category: Annotated[str, typer.Argument(help=CATEGORY_HELP)],
    name: Annotated[str, typer.Argument(help=NAME_HELP)],
    *,
    root: Annotated[
        Path | None,
        typer.Option(
            "--root",
            "-r",
            help="Pasta raiz das ferramentas. Sem ela, usa o único diretório monitorado.",
        ),
    ] = None,
    display_name: Annotated[
        str, typer.Option("--name", "-n", help="Nome exibido. Sem ele, é derivado do nome da pasta.")
    ] = "",
    description: Annotated[str, typer.Option("--description", "-d", help="Descrição de uma linha.")] = "",
) -> None:
    request = ScaffoldRequest(
        category=category,
        name=name,
        root=root.expanduser() if root is not None else None,
        display_name=display_name,
        description=description,
    )
    console.print(scaffold_view(authenticated(ctx).scaffold.create(request)))

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from atrox.application.services.report_service import MAX_REPORT_BYTES
from atrox.domain.errors import DomainValidationError
from atrox.presentation.cli.console import console, print_muted, print_success
from atrox.presentation.cli.context import authenticated
from atrox.presentation.cli.formatters.common import format_bytes
from atrox.presentation.cli.formatters.reports import report_body_view, report_metadata_view, reports_table
from atrox.presentation.cli.prompts import END_OF_TEXT_MARKER, ask_multiline

DEFAULT_LIST_LIMIT = 50
REPORT_ENCODING = "utf-8"

group = typer.Typer(name="reports", help="Relatórios técnicos em Markdown.", no_args_is_help=True)

ReportId = Annotated[int, typer.Argument(help="ID do relatório.")]


def register(root: typer.Typer) -> None:
    root.add_typer(group)


@group.command("create", help="Cria um relatório a partir de um arquivo ou de texto digitado.")
def create_report(
    ctx: typer.Context,
    *,
    title: Annotated[str, typer.Option("--title", help="Título do relatório.")],
    body_file: Annotated[Path | None, typer.Option("--body-file", help="Arquivo Markdown com o conteúdo.")] = None,
    tool: Annotated[int | None, typer.Option("--tool", help="ID da ferramenta associada.")] = None,
    execution: Annotated[int | None, typer.Option("--execution", help="ID da execução associada.")] = None,
    scope: Annotated[str, typer.Option("--scope", help="Escopo autorizado.")] = "",
    environment: Annotated[str, typer.Option("--environment", help="Ambiente do teste.")] = "",
) -> None:
    container = authenticated(ctx)
    body = read_body_file(body_file) if body_file else _ask_body()
    report = container.reports.create(
        title, body, tool_id=tool, execution_id=execution, scope=scope, environment=environment
    )
    print_success(f"Relatório criado (ID {report.id}): {report.path}")


@group.command("list", help="Lista os relatórios recentes.")
def list_reports(
    ctx: typer.Context,
    limit: Annotated[int, typer.Option("--limit", "-n", min=1, max=1_000, help="Quantidade.")] = DEFAULT_LIST_LIMIT,
) -> None:
    reports = authenticated(ctx).reports.recent(limit)
    if not reports:
        print_muted("Nenhum relatório registrado.")
        return
    console.print(reports_table(reports))


@group.command("show", help="Exibe os metadados e o conteúdo de um relatório.")
def show_report(
    ctx: typer.Context,
    report_id: ReportId,
    raw: Annotated[bool, typer.Option("--raw", help="Exibe o Markdown sem formatação.")] = False,
) -> None:
    container = authenticated(ctx)
    reference = next((item for item in container.reports.recent(1_000) if item.id == report_id), None)
    content = container.reports.read(report_id)
    if reference is not None:
        console.print(report_metadata_view(reference))
    console.print(report_body_view(content, raw=raw))


@group.command("export", help="Exporta o relatório em Markdown para outro local.")
def export_report(
    ctx: typer.Context,
    report_id: ReportId,
    destination: Annotated[Path, typer.Argument(help="Arquivo ou diretório de destino.")],
) -> None:
    exported = authenticated(ctx).reports.export(report_id, destination.expanduser())
    print_success(f"Relatório exportado para {exported}")


def read_body_file(path: Path) -> str:
    resolved = path.expanduser()
    if not resolved.is_file():
        raise DomainValidationError(f"Arquivo de conteúdo não encontrado: {resolved}")
    if resolved.stat().st_size > MAX_REPORT_BYTES:
        raise DomainValidationError(f"O arquivo excede o limite de {format_bytes(MAX_REPORT_BYTES)}")
    try:
        return resolved.read_text(encoding=REPORT_ENCODING)
    except UnicodeDecodeError:
        raise DomainValidationError("O arquivo de conteúdo precisa estar em UTF-8") from None


def _ask_body() -> str:
    return ask_multiline(
        f"Digite o conteúdo em Markdown. Finalize com uma linha contendo apenas '{END_OF_TEXT_MARKER}' ou Ctrl+D."
    )

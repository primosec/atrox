from __future__ import annotations

from collections.abc import Sequence

from rich.console import RenderableType
from rich.markdown import Markdown
from rich.table import Table
from rich.text import Text

from atrox.domain.entities import ReportReference
from atrox.presentation.cli.formatters.common import (
    build_table,
    format_datetime,
    key_value_table,
    path_text,
    plain,
    titled_panel,
)
from atrox.presentation.cli.sanitizer import sanitize


def reports_table(reports: Sequence[ReportReference], *, title: str = "Relatórios") -> Table:
    table = build_table("ID", "Título", "Criado em", "Escopo", "Ambiente", "Arquivo", title=title)
    for report in reports:
        table.add_row(
            str(report.id),
            plain(report.title, style="bold"),
            format_datetime(report.created_at),
            plain(report.scope),
            plain(report.environment),
            path_text(report.path),
        )
    return table


def report_metadata_view(report: ReportReference) -> RenderableType:
    rows = [
        ("ID", Text(str(report.id))),
        ("Título", plain(report.title, style="bold")),
        ("Criado em", Text(format_datetime(report.created_at))),
        ("Ferramenta", plain(report.tool_id)),
        ("Execução", plain(report.execution_id)),
        ("Escopo", plain(report.scope)),
        ("Ambiente", plain(report.environment)),
        ("Arquivo", path_text(report.path)),
        ("Hash", plain(str(report.content_hash) if report.content_hash else None)),
    ]
    return titled_panel(key_value_table(rows), "Relatório")


def report_body_view(content: str, *, raw: bool) -> RenderableType:
    cleaned = sanitize(content)
    return Text(cleaned) if raw else Markdown(cleaned, hyperlinks=False)

from __future__ import annotations

from collections.abc import Sequence

from rich.console import Group, RenderableType
from rich.table import Table
from rich.text import Text

from atrox.application.dto import ScanReport
from atrox.domain.entities import WatchedDirectory
from atrox.presentation.cli.formatters.common import (
    build_table,
    format_datetime,
    format_duration,
    key_value_table,
    path_text,
    plain,
    titled_panel,
    yes_no,
)


def directories_table(directories: Sequence[WatchedDirectory]) -> Table:
    table = build_table("ID", "Diretório", "Ativo", "Adicionado em", title="Diretórios monitorados")
    for directory in directories:
        table.add_row(
            str(directory.id),
            path_text(directory.path),
            yes_no(directory.enabled),
            format_datetime(directory.added_at),
        )
    return table


def scan_report_view(report: ScanReport) -> RenderableType:
    duration = (report.finished_at - report.started_at).total_seconds()
    rows = [
        ("Situação", Text("Cancelada", style="warning") if report.cancelled else Text("Concluída", style="success")),
        ("Diretórios verificados", Text(str(report.directories))),
        ("Ferramentas encontradas", Text(str(report.discovered))),
        ("Novas", Text(str(report.created), style="success" if report.created else "")),
        ("Atualizadas", Text(str(report.updated))),
        (
            "Conteúdo alterado",
            Text(str(report.content_changed), style="warning" if report.content_changed else ""),
        ),
        ("Itens ignorados", Text(str(report.skipped), style="muted")),
        ("Falhas", Text(str(len(report.failures)), style="critical" if report.failures else "")),
        ("Avisos do manifesto", Text(str(len(report.warnings)), style="warning" if report.warnings else "")),
        ("Início", Text(format_datetime(report.started_at))),
        ("Duração", Text(format_duration(duration))),
    ]
    sections: list[RenderableType] = [key_value_table(rows)]
    if report.content_changed:
        sections.append(
            Text(
                "\nFerramentas com conteúdo alterado tiveram o perfil de execução revogado e exigem nova revisão.",
                style="warning",
            )
        )
    if report.failures:
        failures = build_table("Caminho", "Falha", title="Falhas")
        for failure in report.failures:
            failures.add_row(path_text(failure.path), plain(failure.message, style="critical"))
        sections.extend([Text(""), failures])
    if report.warnings:
        warnings = build_table("Caminho", "Aviso", title="Avisos do manifesto")
        for warning in report.warnings:
            warnings.add_row(path_text(warning.path), plain(warning.message, style="warning"))
        sections.extend([Text(""), warnings])
    return titled_panel(Group(*sections), "Relatório da varredura")

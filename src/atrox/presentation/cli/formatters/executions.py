from __future__ import annotations

import shlex
from collections.abc import Mapping, Sequence

from rich.console import Group, RenderableType
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from atrox.application.dto import ExecutionPlan
from atrox.domain.entities import ExecutionProfile, ExecutionRecord
from atrox.domain.value_objects import MAX_RESULT_BYTES, RESULT_FILE_VARIABLE, ResultStatus
from atrox.presentation.cli.formatters.common import (
    build_table,
    bullet_list,
    format_bytes,
    format_datetime,
    format_duration,
    joined,
    key_value_table,
    path_text,
    plain,
    risk_text,
    status_text,
    titled_panel,
)

UNAVAILABLE = "Indisponível"
RESULT_TITLE = "Resultado (produzido pela ferramenta)"

_RESULT_STYLES: dict[ResultStatus, str] = {
    ResultStatus.NOT_DECLARED: "muted",
    ResultStatus.CAPTURED: "success",
    ResultStatus.EMPTY: "warning",
    ResultStatus.INVALID: "critical",
    ResultStatus.TOO_LARGE: "critical",
    ResultStatus.UNREADABLE: "critical",
}


def executions_table(
    records: Sequence[ExecutionRecord],
    tool_names: Mapping[int, str],
    profiles: Mapping[int, ExecutionProfile],
    *,
    detailed: bool = False,
    title: str = "Execuções",
) -> Table:
    columns = ["ID", "Ferramenta", "Perfil", "Status", "Início", "Duração", "Código"]
    if detailed:
        columns.extend(["Comando", "Log"])
    table = build_table(*columns, title=title)
    for record in records:
        profile = profiles.get(record.profile_id)
        row: list[RenderableType] = [
            str(record.id),
            plain(tool_names.get(record.tool_id, f"#{record.tool_id}")),
            plain(profile.slug if profile else f"#{record.profile_id}"),
            status_text(record.status),
            format_datetime(record.started_at),
            format_duration(record.duration_seconds),
            plain(record.exit_code),
        ]
        if detailed:
            row.extend([plain(record.command_summary), path_text(record.log_path)])
        table.add_row(*row)
    return table


def plan_view(plan: ExecutionPlan) -> RenderableType:
    rows = [
        ("Ferramenta", plain(f"{plan.tool.name} (ID {plan.tool.id})", style="bold")),
        ("Risco estimado", risk_text(plan.tool.risk_level)),
        ("Perfil", plain(_profile_label(plan.profile))),
        ("Isolamento", plain(plan.profile.isolation.label if plan.profile else None)),
        ("Executável", path_text(plan.command.executable) if plan.command else Text(UNAVAILABLE, style="muted")),
        ("Arquivo de entrada", path_text(plan.tool.entrypoint_path)),
        ("Hash catalogado", plain(str(plan.tool.content_hash) if plan.tool.content_hash else None)),
        ("Argumentos", plain(shlex.join(plan.display_arguments) if plan.display_arguments else None)),
        ("Linha de comando", plain(_command_line(plan))),
        ("Diretório de trabalho", path_text(plan.command.working_directory if plan.command else plan.tool.root_path)),
        ("Ambiente", joined(plan.command.environment.keys()) if plan.command else plain(None)),
        ("Rede", plain(plan.network_policy)),
        ("Caminhos acessíveis", joined(str(path) for path in plan.mounted_paths)),
        ("Limites", plain(_limits(plan.profile))),
        ("Resultado estruturado", plain(result_channel(plan.structured_output))),
    ]
    sections: list[RenderableType] = [key_value_table(rows)]
    if plan.warnings:
        sections.extend([Text(""), Text("Avisos", style="warning"), bullet_list(plan.warnings, "warning")])
    if plan.blockers:
        sections.extend([Text(""), Text("Bloqueios", style="critical"), bullet_list(plan.blockers, "critical")])
    border = "critical" if plan.blockers else "warning" if plan.warnings else "accent"
    return titled_panel(Group(*sections), "Revisão de execução", border_style=border)


def execution_result_view(record: ExecutionRecord) -> Panel:
    rows = [
        ("Execução", Text(str(record.id))),
        ("Status", status_text(record.status)),
        ("Código de saída", plain(record.exit_code)),
        ("Início", Text(format_datetime(record.started_at))),
        ("Fim", Text(format_datetime(record.finished_at))),
        ("Duração", Text(format_duration(record.duration_seconds))),
        ("Log", path_text(record.log_path)),
    ]
    return titled_panel(key_value_table(rows), "Resultado da execução")


def result_channel(declared: bool) -> str:
    if not declared:
        return "não declarado no manifesto"
    return f"JSON em {RESULT_FILE_VARIABLE}, até {format_bytes(MAX_RESULT_BYTES)}"


def structured_result_view(record: ExecutionRecord) -> RenderableType | None:
    status = record.result_status
    if status is ResultStatus.NOT_DECLARED:
        return None
    summary = Text(status.label, style=_RESULT_STYLES[status])
    if status is ResultStatus.CAPTURED:
        summary.append(f": {len(record.result_fields)} campo(s), segredos mascarados")
    if record.result_truncated:
        summary.append("; campos além do limite foram descartados", style="warning")
    parts: list[RenderableType] = [summary]
    if record.result_fields:
        fields = build_table("Campo", "Valor")
        for field in record.result_fields:
            fields.add_row(plain(field.name, style="bold"), plain(field.value))
        parts.append(fields)
    return titled_panel(Group(*parts), RESULT_TITLE)


def _profile_label(profile: ExecutionProfile | None) -> str | None:
    if profile is None:
        return None
    return f"{profile.slug} ({profile.name})"


def _command_line(plan: ExecutionPlan) -> str | None:
    if plan.command is None:
        return None
    launch_count = len(plan.command.arguments) - len(plan.display_arguments)
    visible = (str(plan.command.executable), *plan.command.arguments[:launch_count], *plan.display_arguments)
    return shlex.join(visible)


def _limits(profile: ExecutionProfile | None) -> str | None:
    if profile is None:
        return None
    return f"timeout de {profile.timeout_seconds}s, saída máxima de {format_bytes(profile.max_output_bytes)}"

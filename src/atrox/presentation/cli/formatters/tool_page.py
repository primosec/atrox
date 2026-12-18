from __future__ import annotations

import shlex

from rich.console import Group, RenderableType
from rich.text import Text

from atrox.application.dto import ToolOverview
from atrox.domain.entities import ExecutionRecord, ParameterKind, Tool, ToolParameter
from atrox.domain.value_objects import IntegrityStatus, ToolState
from atrox.presentation.cli.formatters.common import (
    format_datetime,
    format_duration,
    joined,
    key_value_table,
    path_text,
    plain,
    risk_text,
    status_text,
    titled_panel,
    yes_no,
)
from atrox.presentation.cli.formatters.executions import executions_table, structured_result_view
from atrox.presentation.cli.formatters.tools import NO_PROFILE, parameters_table, suggested_profile_text
from atrox.presentation.cli.sanitizer import sanitize

BREADCRUMB_ROOT = "ATROX / Ferramentas"
DATE_FORMAT = "%d/%m/%Y %H:%M"

STATE_STYLES: dict[ToolState, str] = {
    ToolState.REVIEWED: "success",
    ToolState.PENDING_REVIEW: "warning",
    ToolState.CHANGED: "critical",
    ToolState.UNAVAILABLE: "critical",
    ToolState.INCOMPATIBLE: "warning",
    ToolState.DISABLED: "muted",
}

INTEGRITY_STYLES: dict[IntegrityStatus, str] = {
    IntegrityStatus.VERIFIED: "success",
    IntegrityStatus.CHANGED: "critical",
    IntegrityStatus.NOT_REVIEWED: "warning",
    IntegrityStatus.MISSING: "critical",
    IntegrityStatus.NO_ENTRYPOINT: "warning",
    IntegrityStatus.UNVERIFIABLE: "critical",
}

_PLACEHOLDERS: dict[ParameterKind, str] = {
    ParameterKind.FILE: "/caminho/absoluto/arquivo",
    ParameterKind.DIRECTORY: "/caminho/absoluto/diretorio",
    ParameterKind.INTEGER: "NUMERO",
    ParameterKind.TEXT: "VALOR",
    ParameterKind.FLAG: "true",
}


def tool_page_view(overview: ToolOverview) -> RenderableType:
    tool = overview.tool
    heading = Text()
    heading.append(sanitize(tool.name), style="bold")
    if tool.manifest_id:
        heading.append(f"    {tool.manifest_id}", style="muted")
    body = Group(heading, Text(), key_value_table(_summary_rows(overview)))
    sections: list[RenderableType] = [titled_panel(body, f"{BREADCRUMB_ROOT} / {sanitize(tool.name)}")]
    if tool.parameters:
        sections.append(parameters_table(tool.parameters))
    if overview.last_execution is not None:
        structured = structured_result_view(overview.last_execution)
        if structured is not None:
            sections.append(structured)
    sections.append(last_execution_view(overview.last_execution, overview.last_output))
    sections.append(next_step_text(overview))
    history = overview.details.recent_executions
    if len(history) > 1:
        profile = overview.details.profile
        profiles = {profile.id: profile} if profile and profile.id else {}
        sections.append(executions_table(history, {tool.id or 0: tool.name}, profiles, title="Execuções recentes"))
    return Group(*sections)


def _summary_rows(overview: ToolOverview) -> list[tuple[str, RenderableType]]:
    tool = overview.tool
    details = overview.details
    return [
        ("ID", Text(str(tool.id))),
        ("Estado", Text(overview.state.label, style=STATE_STYLES[overview.state])),
        ("Risco estimado", risk_text(tool.risk_level)),
        ("Descrição", plain(tool.description)),
        ("Linguagem", Text(tool.language.value)),
        ("Categoria", plain(details.category.name if details.category else None)),
        ("Versão", plain(tool.version)),
        ("Integridade", integrity_text(overview)),
        ("Perfil", profile_text(overview)),
        ("Perfil sugerido", suggested_profile_text(details)),
        ("ATROX mínimo", plain(str(tool.minimum_atrox_version) if tool.minimum_atrox_version else None)),
        ("Diretório raiz", path_text(tool.root_path)),
        ("Arquivo de entrada", path_text(tool.entrypoint_path)),
        ("Ativa", yes_no(tool.enabled)),
        ("Favorita", yes_no(tool.favorite)),
        ("Tags", joined(tool.tags)),
        ("Notas", plain(tool.notes)),
        ("Última varredura", Text(format_datetime(tool.last_scanned_at))),
    ]


def integrity_text(overview: ToolOverview) -> Text:
    text = Text(overview.integrity.label, style=INTEGRITY_STYLES[overview.integrity])
    reference = overview.tool.content_hash or overview.current_hash
    if reference is not None:
        text.append(f" ({reference})", style="muted")
    return text


def profile_text(overview: ToolOverview) -> Text:
    profile = overview.details.profile
    if profile is None:
        return Text(NO_PROFILE, style="muted")
    approved_at = overview.tool.profile_approved_at
    when = approved_at.astimezone().strftime(DATE_FORMAT) if approved_at else "data não registrada"
    return Text(f"{sanitize(profile.slug)} (aprovado em {when})")


def last_execution_view(record: ExecutionRecord | None, output: tuple[str, ...]) -> RenderableType:
    if record is None:
        return Text("Nenhuma execução registrada para esta ferramenta.", style="muted")
    rows: list[tuple[str, RenderableType]] = [
        ("Execução", Text(str(record.id))),
        ("Status", status_text(record.status)),
        ("Código de saída", plain(record.exit_code)),
        ("Início", Text(format_datetime(record.started_at))),
        ("Duração", Text(format_duration(record.duration_seconds))),
        ("Log", path_text(record.log_path)),
    ]
    parts: list[RenderableType] = [key_value_table(rows)]
    if output:
        parts.extend((Text(), Text("Fim da saída registrada (segredos mascarados)", style="label")))
        parts.extend(Text(sanitize(line)) for line in output)
    return titled_panel(Group(*parts), "Última execução")


def next_step_text(overview: ToolOverview) -> Text:
    return Text(f"Próximo passo: {next_step(overview)}", style=STATE_STYLES[overview.state])


def next_step(overview: ToolOverview) -> str:
    tool = overview.tool
    tool_id = tool.id or 0
    match overview.state:
        case ToolState.DISABLED:
            return f"ative a ferramenta com atrox tools edit {tool_id} --enable"
        case ToolState.UNAVAILABLE:
            return _unavailable_step(overview.integrity, tool_id)
        case ToolState.CHANGED:
            return "revise as alterações do código, rode atrox scan e aprove o perfil novamente"
        case ToolState.PENDING_REVIEW if overview.awaits_approval:
            return f"revise o código e aprove o perfil sugerido com atrox tools approve {tool_id}"
        case ToolState.PENDING_REVIEW:
            return f"revise o código e associe um perfil com atrox tools profile {tool_id} PERFIL"
        case ToolState.INCOMPATIBLE:
            return f"atualize o ATROX para a versão {tool.minimum_atrox_version} ou superior"
        case ToolState.REVIEWED:
            return f"revise o plano e execute com {run_command(tool)}"


def _unavailable_step(integrity: IntegrityStatus, tool_id: int) -> str:
    if integrity is IntegrityStatus.NO_ENTRYPOINT:
        return f"defina o arquivo de entrada com atrox tools edit {tool_id} --entrypoint ARQUIVO"
    if integrity is IntegrityStatus.MISSING:
        return "confira se os arquivos da ferramenta ainda existem e rode atrox scan"
    return "confira as permissões do arquivo de entrada e o limite scanner.max_hash_megabytes"


def run_command(tool: Tool) -> str:
    parts = ["atrox", "run", str(tool.id or 0)]
    for parameter in tool.parameters:
        if parameter.required and parameter.default is None:
            parts.extend(["--param", f"{parameter.name}={_placeholder(parameter)}"])
    return shlex.join(parts)


def _placeholder(parameter: ToolParameter) -> str:
    if parameter.kind is ParameterKind.CHOICE:
        return parameter.choices[0]
    return _PLACEHOLDERS[parameter.kind]

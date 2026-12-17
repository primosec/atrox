from __future__ import annotations

from collections.abc import Mapping, Sequence

from rich.console import Group, RenderableType
from rich.table import Table
from rich.text import Text

from atrox.application.dto import ToolDetails
from atrox.domain.entities import Category, ExecutionProfile, ParameterKind, Tool, ToolParameter
from atrox.domain.value_objects import IsolationLevel
from atrox.presentation.cli.formatters.common import (
    build_table,
    format_bytes,
    format_datetime,
    joined,
    key_value_table,
    path_text,
    plain,
    risk_text,
    titled_panel,
    yes_no,
)
from atrox.presentation.cli.formatters.executions import executions_table

NO_PROFILE = "nenhum"


def tools_table(
    tools: Sequence[Tool],
    categories: Mapping[int, Category],
    profiles: Mapping[int, ExecutionProfile],
) -> Table:
    table = build_table(
        "ID", "Nome", "Categoria", "Linguagem", "Risco", "Perfil", "Favorita", "Tags", title="Ferramentas"
    )
    for tool in tools:
        table.add_row(
            str(tool.id),
            plain(tool.name, style="bold"),
            plain(_category_name(tool.category_id, categories)),
            tool.language.value,
            risk_text(tool.risk_level),
            plain(_profile_slug(tool.execution_profile_id, profiles)),
            yes_no(tool.favorite),
            joined(tool.tags),
        )
    return table


def tool_details_view(details: ToolDetails) -> RenderableType:
    tool = details.tool
    summary = key_value_table(
        [
            ("ID", Text(str(tool.id))),
            ("Nome", plain(tool.name, style="bold")),
            ("Descrição", plain(tool.description)),
            ("Categoria", plain(details.category.name if details.category else None)),
            ("Linguagem", Text(tool.language.value)),
            ("Versão", plain(tool.version)),
            ("Risco estimado", risk_text(tool.risk_level)),
            ("Perfil de execução", plain(details.profile.slug if details.profile else NO_PROFILE)),
            ("Perfil sugerido", suggested_profile_text(details)),
            ("Identificador", plain(str(tool.manifest_id) if tool.manifest_id else None)),
            ("ATROX mínimo", plain(str(tool.minimum_atrox_version) if tool.minimum_atrox_version else None)),
            ("Diretório raiz", path_text(tool.root_path)),
            ("Origem catalogada", path_text(tool.source_path)),
            ("Arquivo de entrada", path_text(tool.entrypoint_path)),
            ("Hash do arquivo", plain(str(tool.content_hash) if tool.content_hash else None)),
            ("Ativa", yes_no(tool.enabled)),
            ("Favorita", yes_no(tool.favorite)),
            ("Tags", joined(tool.tags)),
            ("Notas", plain(tool.notes)),
            ("Cadastrada em", Text(format_datetime(tool.created_at))),
            ("Atualizada em", Text(format_datetime(tool.updated_at))),
            ("Última varredura", Text(format_datetime(tool.last_scanned_at))),
        ]
    )
    sections: list[RenderableType] = [titled_panel(summary, f"Ferramenta {tool.id}")]
    if tool.parameters:
        sections.append(parameters_table(tool.parameters))
    if not details.recent_executions:
        sections.append(Text("Nenhuma execução registrada para esta ferramenta.", style="muted"))
        return Group(*sections)
    profiles = {details.profile.id: details.profile} if details.profile and details.profile.id else {}
    sections.append(executions_table(details.recent_executions, {tool.id or 0: tool.name}, profiles))
    return Group(*sections)


def parameters_table(parameters: Sequence[ToolParameter]) -> Table:
    table = build_table(
        "Nome", "Rótulo", "Tipo", "Forma", "Obrigatório", "Padrão", "Restrições", title="Parâmetros do manifesto"
    )
    for parameter in parameters:
        table.add_row(
            plain(parameter.name, style="bold"),
            plain(parameter.label),
            parameter.kind.label,
            plain(parameter.flag or "posicional"),
            yes_no(parameter.required),
            plain(parameter.default),
            plain(parameter_constraints(parameter)),
        )
    return table


def parameter_constraints(parameter: ToolParameter) -> str:
    if parameter.kind is ParameterKind.CHOICE:
        return ", ".join(parameter.choices)
    if parameter.kind is ParameterKind.INTEGER and (parameter.minimum is not None or parameter.maximum is not None):
        lower = "" if parameter.minimum is None else str(parameter.minimum)
        upper = "" if parameter.maximum is None else str(parameter.maximum)
        return f"{lower}..{upper}"
    if parameter.kind.is_path:
        return "caminho absoluto existente"
    return ""


def suggested_profile_text(details: ToolDetails) -> Text:
    suggested = details.suggested_profile
    if suggested is None:
        return plain(None)
    if details.profile is not None and details.profile.id == suggested.id:
        return Text(f"{suggested.slug} (aprovado)", style="success")
    return Text(
        f"{suggested.slug} (sugestão do manifesto, não aprovada: atrox tools approve {details.tool.id})",
        style="warning",
    )


def profiles_table(profiles: Sequence[ExecutionProfile]) -> Table:
    table = build_table(
        "Slug",
        "Nome",
        "Isolamento",
        "Rede",
        "Timeout",
        "Limite de saída",
        "Interpretadores",
        "Situação",
        title="Perfis de execução",
    )
    for profile in profiles:
        table.add_row(
            plain(profile.slug, style="bold"),
            plain(profile.name),
            profile.isolation.label,
            yes_no(profile.network_allowed),
            f"{profile.timeout_seconds}s",
            format_bytes(profile.max_output_bytes),
            joined(profile.allowed_interpreters),
            profile_availability(profile),
        )
    return table


def profile_availability(profile: ExecutionProfile) -> Text:
    if not profile.enabled:
        return Text("Desativado", style="muted")
    if profile.isolation is IsolationLevel.NONE:
        return Text("Sem execução", style="muted")
    if profile.runs_on_host:
        return Text("Disponível no host", style="warning")
    return Text("Em desenvolvimento", style="muted")


def _category_name(category_id: int | None, categories: Mapping[int, Category]) -> str | None:
    if category_id is None:
        return None
    category = categories.get(category_id)
    return category.slug if category else str(category_id)


def _profile_slug(profile_id: int | None, profiles: Mapping[int, ExecutionProfile]) -> str:
    if profile_id is None:
        return NO_PROFILE
    profile = profiles.get(profile_id)
    return profile.slug if profile else str(profile_id)

from __future__ import annotations

from pathlib import Path, PurePath
from typing import TYPE_CHECKING, Annotated

import typer

from atrox.application.dto import ManualToolRegistration, ToolUpdate
from atrox.domain.entities import ExecutionProfile, Tool
from atrox.domain.errors import DomainValidationError
from atrox.domain.ports import ToolQuery
from atrox.domain.value_objects import Language, RiskLevel
from atrox.presentation.cli.commands.lookups import (
    categories_by_id,
    category_id_for,
    is_none_keyword,
    profile_for,
    profiles_by_id,
)
from atrox.presentation.cli.console import console, print_muted, print_success, print_warning
from atrox.presentation.cli.context import authenticated
from atrox.presentation.cli.errors import CANCELLED, ExitCode, report
from atrox.presentation.cli.formatters.tool_page import tool_page_view
from atrox.presentation.cli.formatters.tools import tools_table
from atrox.presentation.cli.prompts import confirm

if TYPE_CHECKING:
    from atrox.bootstrap.container import Container

DEFAULT_LIST_LIMIT = 200
TAG_SEPARATOR = ","

group = typer.Typer(name="tools", help="Consulta e mantém o catálogo de ferramentas.", no_args_is_help=True)


def register(root: typer.Typer) -> None:
    root.add_typer(group)


@group.command("list", help="Lista ferramentas com filtros opcionais.")
def list_tools(
    ctx: typer.Context,
    *,
    search: Annotated[str, typer.Option("--search", "-s", help="Texto para busca por nome ou descrição.")] = "",
    category: Annotated[str | None, typer.Option("--category", "-c", help="Slug da categoria.")] = None,
    language: Annotated[Language | None, typer.Option("--language", "-l", help="Linguagem.")] = None,
    risk: Annotated[RiskLevel | None, typer.Option("--risk", "-r", help="Nível de risco.")] = None,
    tag: Annotated[str | None, typer.Option("--tag", "-t", help="Tag.")] = None,
    favorites: Annotated[bool, typer.Option("--favorites", "-f", help="Somente favoritas.")] = False,
    limit: Annotated[int, typer.Option("--limit", min=1, max=5_000, help="Quantidade máxima.")] = DEFAULT_LIST_LIMIT,
) -> None:
    container = authenticated(ctx)
    query = ToolQuery(
        text=search.strip(),
        category_id=category_id_for(container, category),
        language=language,
        risk_level=risk,
        tag=tag.strip().lower() if tag else None,
        favorites_only=favorites,
        limit=limit,
    )
    tools = container.catalog.search(query)
    if not tools:
        print_muted("Nenhuma ferramenta encontrada com os filtros informados.")
        return
    console.print(tools_table(tools, categories_by_id(container), profiles_by_id(container)))
    print_muted(f"{len(tools)} ferramenta(s) listada(s).")


@group.command(
    "show",
    help="Página da ferramenta: estado, integridade verificada agora, parâmetros, perfil e última execução.",
)
def show_tool(ctx: typer.Context, tool_id: Annotated[int, typer.Argument(help="ID da ferramenta.")]) -> None:
    console.print(tool_page_view(authenticated(ctx).tool_overview.overview(tool_id)))


@group.command("edit", help="Edita metadados. Alterar o arquivo de entrada revoga o perfil de execução.")
def edit_tool(
    ctx: typer.Context,
    *,
    tool_id: Annotated[int, typer.Argument(help="ID da ferramenta.")],
    name: Annotated[str | None, typer.Option("--name", help="Nome.")] = None,
    description: Annotated[str | None, typer.Option("--description", help="Descrição.")] = None,
    category: Annotated[str | None, typer.Option("--category", help="Slug da categoria ou 'none'.")] = None,
    language: Annotated[Language | None, typer.Option("--language", help="Linguagem.")] = None,
    entrypoint: Annotated[str | None, typer.Option("--entrypoint", help="Arquivo de entrada relativo à raiz.")] = None,
    clear_entrypoint: Annotated[bool, typer.Option("--clear-entrypoint", help="Remove o arquivo de entrada.")] = False,
    version: Annotated[str | None, typer.Option("--version", help="Versão.")] = None,
    risk: Annotated[RiskLevel | None, typer.Option("--risk", help="Nível de risco.")] = None,
    notes: Annotated[str | None, typer.Option("--notes", help="Notas.")] = None,
    tags: Annotated[
        str | None, typer.Option("--tags", help="Tags separadas por vírgula (substitui as atuais).")
    ] = None,
    enabled: Annotated[bool | None, typer.Option("--enable/--disable", help="Ativa ou desativa.")] = None,
) -> None:
    container = authenticated(ctx)
    tool = container.catalog.details(tool_id).tool
    update = ToolUpdate(
        name=tool.name if name is None else name,
        description=tool.description if description is None else description,
        category_id=tool.category_id if category is None else category_id_for(container, category),
        language=language or tool.language,
        entrypoint=_edited_entrypoint(tool, entrypoint, clear_entrypoint),
        version=tool.version if version is None else version,
        risk_level=risk or tool.risk_level,
        notes=tool.notes if notes is None else notes,
        tags=tuple(sorted(tool.tags)) if tags is None else split_tags(tags),
        enabled=tool.enabled if enabled is None else enabled,
    )
    if update == _current_state(tool):
        print_muted("Nenhuma alteração informada.")
        raise typer.Exit(ExitCode.INVALID_INPUT)
    stored = container.catalog.update(tool_id, update)
    print_success(f"Ferramenta {stored.id} atualizada: {stored.name}")
    if stored.entrypoint != tool.entrypoint:
        print_warning(
            "O arquivo de entrada mudou: perfil de execução e hash foram revogados. Revise antes de executar."
        )


@group.command("fav", help="Marca uma ferramenta como favorita.")
def favorite_tool(ctx: typer.Context, tool_id: Annotated[int, typer.Argument(help="ID da ferramenta.")]) -> None:
    stored = authenticated(ctx).catalog.set_favorite(tool_id, True)
    print_success(f"Ferramenta marcada como favorita: {stored.name}")


@group.command("unfav", help="Remove a marcação de favorita.")
def unfavorite_tool(ctx: typer.Context, tool_id: Annotated[int, typer.Argument(help="ID da ferramenta.")]) -> None:
    stored = authenticated(ctx).catalog.set_favorite(tool_id, False)
    print_success(f"Ferramenta removida das favoritas: {stored.name}")


@group.command("profile", help="Associa um perfil de execução (slug) ou remove a associação com 'none'.")
def assign_profile(
    ctx: typer.Context,
    tool_id: Annotated[int, typer.Argument(help="ID da ferramenta.")],
    profile_slug: Annotated[str, typer.Argument(metavar="PERFIL", help="Slug do perfil ou 'none'.")],
) -> None:
    container = authenticated(ctx)
    if is_none_keyword(profile_slug):
        stored = container.catalog.assign_profile(tool_id, None)
        print_success(f"Perfil de execução removido: {stored.name}")
        return
    profile = profile_for(container, profile_slug)
    if profile.runs_on_host and not _confirm_host_profile(container, tool_id):
        raise typer.Exit(report(CANCELLED))
    _store_profile(container, tool_id, profile)


@group.command(
    "approve",
    help="Revisa e aprova o perfil sugerido pelo manifesto. O hash do arquivo de entrada é fixado.",
)
def approve_suggested_profile(
    ctx: typer.Context,
    tool_id: Annotated[int, typer.Argument(help="ID da ferramenta.")],
) -> None:
    container = authenticated(ctx)
    details = container.catalog.details(tool_id)
    suggested = details.suggested_profile
    if suggested is None:
        raise DomainValidationError(
            "O manifesto desta ferramenta não sugere um perfil válido; use 'atrox tools profile' para escolher um"
        )
    print_warning(
        f"O manifesto de '{details.tool.name}' sugere o perfil {suggested.slug}. O manifesto não é confiável: "
        "aprove somente depois de revisar o código da ferramenta."
    )
    approved = (
        _confirm_host_profile(container, tool_id)
        if suggested.runs_on_host
        else confirm(f"Aprovar o perfil {suggested.slug}?")
    )
    if not approved:
        raise typer.Exit(report(CANCELLED))
    _store_profile(container, tool_id, suggested)


@group.command("add", help="Cadastra uma ferramenta manualmente, sem executar nada.")
def add_tool(
    ctx: typer.Context,
    *,
    name: Annotated[str, typer.Option("--name", help="Nome da ferramenta.")],
    path: Annotated[Path, typer.Option("--path", help="Diretório raiz da ferramenta.")],
    entrypoint: Annotated[str | None, typer.Option("--entrypoint", help="Arquivo de entrada relativo à raiz.")] = None,
    language: Annotated[Language, typer.Option("--language", help="Linguagem.")] = Language.UNKNOWN,
    category: Annotated[str | None, typer.Option("--category", help="Slug da categoria.")] = None,
    description: Annotated[str, typer.Option("--description", help="Descrição.")] = "",
    tags: Annotated[str, typer.Option("--tags", help="Tags separadas por vírgula.")] = "",
) -> None:
    container = authenticated(ctx)
    registration = ManualToolRegistration(
        name=name,
        root_path=path.expanduser(),
        entrypoint=PurePath(entrypoint) if entrypoint else None,
        language=language,
        category_id=category_id_for(container, category),
        description=description,
        tags=split_tags(tags),
    )
    stored = container.catalog.register(registration)
    print_success(f"Ferramenta cadastrada (ID {stored.id}): {stored.name}")
    print_muted("Revise os metadados e associe um perfil com 'atrox tools profile' antes de executar.")


@group.command("remove", help="Remove uma ferramenta do catálogo. Nenhum arquivo é apagado do disco.")
def remove_tool(ctx: typer.Context, tool_id: Annotated[int, typer.Argument(help="ID da ferramenta.")]) -> None:
    container = authenticated(ctx)
    tool = container.catalog.details(tool_id).tool
    if not confirm(f"Remover '{tool.name}' (ID {tool_id}) do catálogo?"):
        raise typer.Exit(report(CANCELLED))
    container.catalog.remove(tool_id)
    print_success(f"Ferramenta removida do catálogo: {tool.name}")


def split_tags(raw: str) -> tuple[str, ...]:
    return tuple(tag.strip() for tag in raw.split(TAG_SEPARATOR) if tag.strip())


def _edited_entrypoint(tool: Tool, entrypoint: str | None, clear: bool) -> PurePath | None:
    if clear:
        return None
    if entrypoint is None:
        return tool.entrypoint
    return PurePath(entrypoint)


def _current_state(tool: Tool) -> ToolUpdate:
    return ToolUpdate(
        name=tool.name,
        description=tool.description,
        category_id=tool.category_id,
        language=tool.language,
        entrypoint=tool.entrypoint,
        version=tool.version,
        risk_level=tool.risk_level,
        notes=tool.notes,
        tags=tuple(sorted(tool.tags)),
        enabled=tool.enabled,
    )


def _store_profile(container: Container, tool_id: int, profile: ExecutionProfile) -> None:
    stored = container.catalog.assign_profile(tool_id, profile.id)
    print_success(f"Perfil {profile.slug} associado a {stored.name}")
    if profile.permits_execution and not profile.runs_on_host:
        print_warning("Execução neste perfil isolado está em desenvolvimento e permanecerá bloqueada.")


def _confirm_host_profile(container: Container, tool_id: int) -> bool:
    tool = container.catalog.details(tool_id).tool
    print_warning(
        f"O perfil selecionado permite executar '{tool.name}' diretamente no host, sem isolamento de rede "
        "ou de sistema de arquivos. Associe somente ferramentas revisadas."
    )
    return confirm("Confirmar a associação?")

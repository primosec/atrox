from __future__ import annotations

from collections.abc import Sequence

from url_collector import TOOL_NAME, TOOL_VERSION
from url_collector.domain.result import CollectionPlan, CollectionResult
from url_collector.domain.text import printable
from url_collector.domain.urls import MAX_URL_LENGTH
from url_collector.reports.presentation import (
    AUTHORIZATION,
    MASK_NOTE,
    discard_summary,
    display_url,
    number,
    observations,
    reasons,
    scope_label,
    source_summary,
    status_label,
    traffic,
)

INDENT = "  "
LABEL_WIDTH = 24
MAX_TEXT_HOSTS = 50
MAX_TEXT_EXAMPLES = 10
MAX_TEXT_INTERESTING = 100
MAX_TEXT_PARAMETERS = 50
MEBIBYTE = 1_024 * 1_024


def render_plan(plan: CollectionPlan) -> str:
    rows = [
        *(_row("Fonte", f"{source.kind.label}: {display_url(source.location)}") for source in plan.sources),
        _row("Escopo", scope_label(plan)),
        _row("Tráfego", traffic(plan)),
        _row(
            "Limites",
            f"arquivo até {plan.max_input_bytes // MEBIBYTE} MiB, até {number(plan.max_urls)} URLs únicas, "
            f"URL de até {number(MAX_URL_LENGTH)} caracteres",
        ),
    ]
    if plan.uses_network:
        rows.append(_row("Wayback Machine", f"até {number(plan.wayback_limit)} linhas em até {plan.wayback_timeout} s"))
    if plan.export_dir is not None:
        rows.append(_row("Exportação", f"arquivo novo em {printable(str(plan.export_dir), 200)}, permissão 0600"))
    rows.extend(plan.notes)
    rows.append("O alvo nunca é contatado: só o arquivo informado e, com --wayback, o arquivo público da web.")
    return f"{TOOL_NAME} {TOOL_VERSION}\n" + _section("Plano", rows)


def render_text(result: CollectionResult) -> str:
    sections = [
        _summary(result),
        _hosts(result),
        _categories(result),
        _interesting(result),
        _parameters(result),
        _sensitive(result),
        _export(result),
        _observations(result),
    ]
    return "\n".join(section for section in sections if section)


def _summary(result: CollectionResult) -> str:
    organization = result.organization
    rows = [
        _row("Escopo", scope_label(result.plan)),
        _row("Situação", status_label(result)),
        *(_row("Fonte", source_summary(report)) for report in result.sources),
        _row("URLs únicas", number(len(organization.entries))),
        _row("Hosts", number(len(organization.hosts))),
    ]
    discarded = discard_summary(result.intake)
    if discarded:
        rows.append(_row("Descartadas", discarded))
    rows.extend(
        [
            _row("Caminhos de interesse", number(len(organization.interesting))),
            _row("Parâmetros distintos", number(len(organization.parameters))),
            _row("Duração", f"{result.duration_seconds:.2f} s"),
        ]
    )
    return _section("Resumo", rows)


def _hosts(result: CollectionResult) -> str:
    hosts = result.organization.hosts
    rows = [f"{number(item.count):>7}  {item.host}" for item in hosts[:MAX_TEXT_HOSTS]]
    rows.extend(_hidden(len(hosts) - MAX_TEXT_HOSTS, "host(s)"))
    return _section("Hosts", rows) if rows else ""


def _categories(result: CollectionResult) -> str:
    rows: list[str] = []
    for group in result.organization.categories:
        rows.append(f"{group.category.label} ({number(group.count)})")
        rows.extend(f"{INDENT * 2}{display_url(url)}" for url in group.urls[:MAX_TEXT_EXAMPLES])
        rows.extend(f"{INDENT}{row}" for row in _hidden(group.count - MAX_TEXT_EXAMPLES, "URL(s)"))
    return _section("Por tipo de arquivo", rows) if rows else ""


def _interesting(result: CollectionResult) -> str:
    entries = result.organization.interesting
    rows = [f"{display_url(entry.url)}  [{reasons(entry)}]" for entry in entries[:MAX_TEXT_INTERESTING]]
    rows.extend(_hidden(len(entries) - MAX_TEXT_INTERESTING, "URL(s)"))
    return _section("Caminhos de interesse", [*rows, AUTHORIZATION]) if rows else ""


def _parameters(result: CollectionResult) -> str:
    parameters = result.organization.parameters
    rows = [
        f"{number(item.count):>7}  {item.name}" + ("  (sensível, valor oculto)" if item.sensitive else "")
        for item in parameters[:MAX_TEXT_PARAMETERS]
    ]
    rows.extend(_hidden(len(parameters) - MAX_TEXT_PARAMETERS, "parâmetro(s)"))
    return _section("Parâmetros (URLs em que aparecem)", rows) if rows else ""


def _sensitive(result: CollectionResult) -> str:
    sensitive = result.organization.sensitive_parameters
    rows = [f"{item.name} ({number(item.count)})" for item in sensitive[:MAX_TEXT_PARAMETERS]]
    rows.extend(_hidden(len(sensitive) - MAX_TEXT_PARAMETERS, "parâmetro(s)"))
    return _section("Parâmetros que parecem sensíveis", [*rows, MASK_NOTE]) if rows else ""


def _export(result: CollectionResult) -> str:
    export = result.export
    if export is None or not export.succeeded:
        return ""
    return _section("Exportação", [_row("Arquivo", printable(export.path, 300)), _row("URLs", number(export.urls))])


def _observations(result: CollectionResult) -> str:
    rows = list(observations(result))
    if result.organization.entries and not _exported(result):
        rows.append("A lista completa sai com --export-dir ou, até o limite de tamanho, com --format=json.")
    return _section("Observações", rows) if rows else ""


def _exported(result: CollectionResult) -> bool:
    return result.export is not None and result.export.succeeded


def _hidden(count: int, noun: str) -> list[str]:
    return [f"... e mais {number(count)} {noun}"] if count > 0 else []


def _row(label: str, value: str) -> str:
    return f"{label:<{LABEL_WIDTH}}{value}"


def _section(title: str, rows: Sequence[str]) -> str:
    return "\n".join([title, "-" * len(title), *(f"{INDENT}{row}" for row in rows)]) + "\n"

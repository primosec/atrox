from __future__ import annotations

from collections.abc import Sequence

from asn_explorer import TOOL_NAME, TOOL_VERSION
from asn_explorer.domain.asn import format_asn
from asn_explorer.domain.result import ExplorationResult, PlannedQuery
from asn_explorer.domain.target import ExplorationTarget
from asn_explorer.reports.presentation import (
    AUTHORIZATION,
    NEIGHBOUR_CAVEAT,
    address_summary,
    asn_label,
    asn_range,
    date,
    neighbour_detail,
    neighbour_summary,
    number,
    period,
    prefix_label,
    prefix_summary,
    yes_no,
)

INDENT = "  "
LABEL_WIDTH = 24


def render_plan(target: ExplorationTarget, plan: Sequence[PlannedQuery]) -> str:
    lines = [f"{TOOL_NAME} {TOOL_VERSION}", f"Alvo: {target.label}", "Consultas planejadas:"]
    lines.extend(
        f"{INDENT}[{query.traffic}] {query.source}: GET {query.destination} ({query.description})" for query in plan
    )
    lines.append(AUTHORIZATION)
    return "\n".join(lines) + "\n"


def render_text(result: ExplorationResult, *, max_prefixes: int, max_neighbours: int) -> str:
    sections = [
        _summary(result),
        _registry(result),
        _overview(result),
        _prefixes(result, max_prefixes),
        _neighbours(result, max_neighbours),
        _observations(result),
        _sources(result),
    ]
    return "\n".join(section for section in sections if section)


def _summary(result: ExplorationResult) -> str:
    rows = [_row("Alvo", result.target.label)]
    if result.origin is not None:
        origin = result.origin
        rows.append(_row("Prefixo do IP", origin.prefix or "não anunciado"))
        rows.append(_row("ASN de origem", ", ".join(format_asn(asn) for asn in origin.asns) or "nenhum"))
    if result.asn is not None:
        rows.append(_row("ASN explorado", asn_label(result.asn)))
    rows.append(_row("Duração", f"{result.duration_seconds:.2f} s"))
    return _section("Resumo", rows)


def _registry(result: ExplorationResult) -> str:
    record = result.registry
    if record is None:
        return ""
    rows = [
        _row("Registro regional", record.registry),
        _row("Identificador", record.handle),
        _row("Nome", record.name),
        _row("Organização", record.organization or "não informada"),
        _row("Descrição do registro", record.description),
        _row("País", record.country),
        _row("Faixa registrada", asn_range(record)),
        _row("Tipo de alocação", record.allocation),
        _row("Situação", ", ".join(record.statuses)),
        _row("Registrado em", date(record.registered_at)),
        _row("Última alteração", date(record.last_changed_at)),
        _row("Contato de abuso", ", ".join(record.abuse_emails) or "não informado"),
        _row("Servidor WHOIS", record.whois_server),
    ]
    return _section("Registro (RDAP)", rows)


def _overview(result: ExplorationResult) -> str:
    overview = result.overview
    if overview is None:
        return ""
    rows = [
        _row("Detentor", overview.holder or "não informado"),
        _row("Anunciado no BGP", yes_no(overview.announced)),
        _row("Bloco de origem", overview.block),
    ]
    return _section("Anúncio no BGP (RIPEstat)", rows)


def _prefixes(result: ExplorationResult, limit: int) -> str:
    report = result.prefixes
    if report is None:
        return ""
    rows = [
        _row("Período", period(report.window_start, report.window_end)),
        _row("Prefixos", prefix_summary(report)),
        _row("Espaço anunciado", address_summary(report)),
    ]
    if report.withdrawn:
        rows.append(_row("Retirados no período", number(len(report.withdrawn))))
    listed = report.prefixes[:limit]
    rows.extend(f"{INDENT}{prefix_label(prefix)}" for prefix in listed)
    hidden = len(report.prefixes) - len(listed)
    if hidden > 0:
        rows.append(f"{INDENT}... mais {number(hidden)} (use --max-prefixes ou --format=json)")
    if report.discarded:
        rows.append(f"{number(report.discarded)} entrada(s) inválida(s) da fonte descartada(s)")
    if report.truncated:
        rows.append("Lista da fonte acima do limite de leitura: contagens parciais")
    return _section(f"Prefixos anunciados ({number(len(report.prefixes))})", rows)


def _neighbours(result: ExplorationResult, limit: int) -> str:
    report = result.neighbours
    if report is None:
        return ""
    rows = [_row("Posição", neighbour_summary(report))]
    listed = report.neighbours[:limit]
    rows.extend(f"{INDENT}{format_asn(item.asn):<14}{neighbour_detail(item)}" for item in listed)
    hidden = len(report.neighbours) - len(listed)
    if hidden > 0:
        rows.append(f"{INDENT}... mais {number(hidden)} (use --max-neighbours ou --format=json)")
    if report.discarded:
        rows.append(f"{number(report.discarded)} entrada(s) inválida(s) da fonte descartada(s)")
    rows.append(NEIGHBOUR_CAVEAT)
    return _section(f"Vizinhos BGP ({number(len(report.neighbours))})", rows)


def _observations(result: ExplorationResult) -> str:
    rows = [*(f"Erro em {error.describe}" for error in result.errors), *result.notes]
    if result.skipped:
        rows.append("Roteamento não consultado (--registry-only)")
    return _section("Observações", rows) if rows else ""


def _sources(result: ExplorationResult) -> str:
    rows = [f"{source.name}: {source.url}" for source in result.sources]
    rows.append(AUTHORIZATION)
    return _section("Fontes", rows)


def _row(label: str, value: str) -> str:
    return f"{label:<{LABEL_WIDTH}}{value}" if value else ""


def _section(title: str, rows: Sequence[str]) -> str:
    lines = [title, "-" * len(title), *(f"{INDENT}{row}" for row in rows if row)]
    return "\n".join(lines) + "\n"

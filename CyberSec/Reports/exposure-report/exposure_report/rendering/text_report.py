from __future__ import annotations

from exposure_report import TOOL_NAME, TOOL_VERSION
from exposure_report.domain.report import ExposureReport, ReportPlan
from exposure_report.domain.text import printable
from exposure_report.rendering.presentation import (
    TRAFFIC,
    asset_summary,
    observations,
    output_description,
    severity_summary,
    skip_summary,
    source_date,
    source_labels,
    stale_summary,
    status_label,
    tool_status_label,
    tools_summary,
)

LABEL_WIDTH = 24
MAX_LISTED_FINDINGS = 20
MAX_LISTED_SKIPPED = 30
MAX_LISTED_FILES = 50


def render_plan(plan: ReportPlan) -> str:
    rows = [
        ("Ferramenta", f"{TOOL_NAME} {TOOL_VERSION}"),
        ("Pasta de entrada", plan.input_display),
        ("Arquivos JSON a ler", f"{len(plan.files)} ({_size(plan.bytes_to_read)})"),
        ("Ignorados na listagem", skip_summary(plan.skipped)),
        ("Outros arquivos", f"{plan.other_files} sem extensão .json, não lidos"),
        ("Saída", output_description(plan)),
        ("Título", printable(plan.title, 200)),
        ("Severidade mínima", plan.min_severity.label),
        ("Resultado antigo após", f"{plan.max_age_days} dias"),
        ("Tráfego de rede", TRAFFIC),
    ]
    lines = _section("Plano", rows)
    lines.extend(f"  ler  {item.display} ({_size(item.size)})" for item in plan.files[:MAX_LISTED_FILES])
    if len(plan.files) > MAX_LISTED_FILES:
        lines.append(f"  ... mais {len(plan.files) - MAX_LISTED_FILES} arquivo(s)")
    return "\n".join(lines) + "\n"


def render_text(report: ExposureReport) -> str:
    written = report.written
    rows = [
        ("Situação", status_label(report)),
        ("Fontes reconhecidas", f"{len(report.sources)} ({tools_summary(report)})"),
        ("Arquivos ignorados", skip_summary(report.skipped)),
        ("Ativos", f"{len(report.inventory.entries)} ({asset_summary(report)})"),
        ("Achados", severity_summary(report)),
        ("Resultados antigos", stale_summary(report)),
        ("Duração", f"{report.duration_seconds:.2f} s"),
    ]
    if written is not None and written.succeeded:
        rows.append(("Relatório Markdown", f"{printable(written.path, 300)} ({_size(written.size)})"))
    lines = _section("Resumo", rows)
    lines.append("")
    lines.extend(_sources(report))
    lines.extend(_skipped(report))
    lines.extend(_findings(report))
    notes = observations(report)
    if notes:
        lines.extend(["", *_title("Observações"), *(f"  {printable(note, 500)}" for note in notes)])
    return "\n".join(lines) + "\n"


def _sources(report: ExposureReport) -> list[str]:
    if not report.sources:
        return []
    lines = _title("Fontes")
    lines.extend(
        f"  {source.label:<4} {source.display}  {source.tool_name} {printable(source.tool_version, 40)}  "
        f"{source_date(source)}  {tool_status_label(printable(source.status, 40))}  "
        f"alvo {printable(source.target, 120)}"
        for source in report.sources
    )
    return [*lines, ""]


def _skipped(report: ExposureReport) -> list[str]:
    if not report.skipped:
        return []
    lines = _title("Arquivos ignorados")
    for item in report.skipped[:MAX_LISTED_SKIPPED]:
        detail = f" ({printable(item.detail, 160)})" if item.detail else ""
        lines.append(f"  {item.display}: {item.reason.label}{detail}")
    if len(report.skipped) > MAX_LISTED_SKIPPED:
        lines.append(f"  ... mais {len(report.skipped) - MAX_LISTED_SKIPPED} arquivo(s)")
    return [*lines, ""]


def _findings(report: ExposureReport) -> list[str]:
    visible = report.visible_findings
    lines = _title(
        f"Principais achados (até {MAX_LISTED_FINDINGS}, severidade mínima {report.plan.min_severity.label})"
    )
    if not visible:
        return [*lines, "  nenhum"]
    lines.extend(
        f"  [{finding.severity.label}] {printable(finding.title, 160)} | {printable(finding.asset, 120)} | "
        f"{source_labels(report, finding.sources)}"
        for finding in visible[:MAX_LISTED_FINDINGS]
    )
    if len(visible) > MAX_LISTED_FINDINGS:
        lines.append(f"  ... mais {len(visible) - MAX_LISTED_FINDINGS} achado(s); veja o relatório Markdown ou o JSON")
    lines.append("  Achados são indícios para revisão, não vulnerabilidades confirmadas.")
    return lines


def _section(title: str, rows: list[tuple[str, str]]) -> list[str]:
    return [*_title(title), *(f"  {label:<{LABEL_WIDTH}}{value}" for label, value in rows)]


def _title(title: str) -> list[str]:
    return [title, "-" * len(title)]


def _size(size: int) -> str:
    if size < 1_024:
        return f"{size} B"
    if size < 1_048_576:
        return f"{size / 1_024:.1f} KiB"
    return f"{size / 1_048_576:.1f} MiB"

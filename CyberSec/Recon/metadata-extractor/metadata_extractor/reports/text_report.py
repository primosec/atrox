from __future__ import annotations

from collections.abc import Iterable

from metadata_extractor import TOOL_NAME, TOOL_VERSION
from metadata_extractor.domain.report import ExtractionPlan, ExtractionResult, FileReport
from metadata_extractor.reports.presentation import (
    DETAIL_BUDGET_BYTES,
    NO_TRAFFIC,
    READ_ONLY,
    duration,
    expected_label,
    findings_label,
    limits_label,
    number,
    observations,
    plan_observations,
    severity_counts,
    size_label,
    status_label,
    target_label,
    types_label,
    with_findings,
    with_metadata,
)

LABEL_WIDTH = 24


def render_plan(plan: ExtractionPlan) -> str:
    lines = [f"{TOOL_NAME} {TOOL_VERSION}", *_heading("Plano")]
    lines += _rows(
        [
            ("Alvo", target_label(plan)),
            ("Tráfego de rede", NO_TRAFFIC),
            ("Arquivos encontrados", f"{number(len(plan.files))}, {size_label(plan.bytes_to_read)} a ler"),
            ("Limites", limits_label(plan)),
        ]
    )
    lines.append(f"  {READ_ONLY}")
    if plan.files:
        lines += ["", *_heading("Arquivos")]
        lines += [
            f"  {item.display}  {size_label(item.size)}  {expected_label(item)}  {item.action.label}"
            for item in plan.files
        ]
    lines += _skipped(plan)
    lines += _section("Observações", plan_observations(plan))
    return "\n".join(lines) + "\n"


def render_text(result: ExtractionResult) -> str:
    lines = [f"{TOOL_NAME} {TOOL_VERSION}", *_heading("Resumo"), *_summary(result)]
    used = 0
    compact: list[str] = []
    for item in result.files:
        section = ["", *_file_section(item)]
        size = sum(len(line.encode()) + 1 for line in section)
        if used + size > DETAIL_BUDGET_BYTES:
            compact.append(_compact(item))
            continue
        used += size
        lines += section
    if compact:
        lines += ["", *_heading("Arquivos sem detalhes (limite de saída)"), *compact]
    lines += _skipped(result.plan)
    lines += _section("Observações", observations(result))
    return "\n".join(lines) + "\n"


def _summary(result: ExtractionResult) -> list[str]:
    return _rows(
        [
            ("Alvo", target_label(result.plan)),
            ("Situação", status_label(result)),
            ("Arquivos lidos", f"{number(result.read_count)} de {number(len(result.plan.files))}"),
            ("Com metadados", number(with_metadata(result))),
            ("Com pontos de atenção", number(with_findings(result))),
            ("Pontos de atenção", findings_label(severity_counts(result))),
            ("Tipos", types_label(result.files) or "nenhum"),
            ("Tráfego de rede", NO_TRAFFIC),
            ("Duração", duration(result.duration_seconds)),
        ]
    )


def _file_section(item: FileReport) -> list[str]:
    lines = _heading(f"Arquivo {item.display}")
    rows = [("Tipo", item.detected.label), ("Tamanho", size_label(item.size))]
    if item.sha256:
        rows.append(("SHA-256", item.sha256))
    rows.append(("Situação", item.status.label))
    lines += _rows(rows)
    for category, fields in item.fields_by_category():
        lines += ["", f"  {category.label}"]
        lines += [f"    {field.label}: {field.value} [{field.source}]" for field in fields]
    if item.findings:
        lines += ["", "  Pontos de atenção"]
        for finding in item.findings:
            lines.append(f"    [{finding.severity.label}] {finding.title}: {finding.evidence}")
            lines.append(f"      {finding.explanation}")
    if item.notes:
        lines += ["", "  Observações", *(f"    {note}" for note in item.notes)]
    return lines


def _compact(item: FileReport) -> str:
    return (
        f"  {item.display}: {item.detected.label}, {size_label(item.size)}, {number(len(item.fields))} campo(s), "
        f"{number(len(item.findings))} ponto(s) de atenção"
    )


def _skipped(plan: ExtractionPlan) -> list[str]:
    if not plan.skipped:
        return []
    lines = ["", *_heading(f"Itens ignorados ({number(plan.skipped_total)})")]
    lines += [f"  {entry.display}: {entry.reason.label}" for entry in plan.skipped]
    hidden = plan.skipped_total - len(plan.skipped)
    if hidden > 0:
        lines.append(f"  e mais {number(hidden)} item(ns)")
    return lines


def _section(title: str, rows: Iterable[str]) -> list[str]:
    items = list(rows)
    if not items:
        return []
    return ["", *_heading(title), *(f"  {row}" for row in items)]


def _heading(title: str) -> list[str]:
    return [title, "-" * len(title)]


def _rows(rows: Iterable[tuple[str, str]]) -> list[str]:
    return [f"  {label:<{LABEL_WIDTH}}{value}" for label, value in rows]

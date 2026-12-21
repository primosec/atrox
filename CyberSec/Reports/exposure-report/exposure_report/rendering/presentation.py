from __future__ import annotations

from collections import Counter
from datetime import datetime

from exposure_report.domain.assets import ORDERED_KINDS
from exposure_report.domain.report import ExposureReport, ReportPlan
from exposure_report.domain.severity import ORDERED_SEVERITIES
from exposure_report.domain.sources import SkippedFile, SkipReason, SourceFile

TRAFFIC = "nenhum: só leitura de arquivos JSON locais"
STATUS_LABELS = {
    "ok": "concluído",
    "partial": "parcial (limite atingido ou relatório não gravado)",
    "interrupted": "interrompido (resultado parcial)",
    "failed": "nenhuma fonte reconhecida",
}
TOOL_STATUS_LABELS = {
    "ok": "concluída",
    "partial": "parcial",
    "interrupted": "interrompida",
    "failed": "falhou",
}
STALE_MARK = "antigo"
DISCLAIMER = (
    "Os achados são indícios para revisão em escopo autorizado, montados a partir do que cada ferramenta registrou. "
    "Nenhum deles é vulnerabilidade confirmada nem prova de exploração."
)


def status(report: ExposureReport) -> str:
    if report.interrupted:
        return "interrupted"
    if not report.succeeded:
        return "failed"
    return "partial" if report.partial else "ok"


def status_label(report: ExposureReport) -> str:
    return STATUS_LABELS[status(report)]


def tool_status_label(value: str) -> str:
    return TOOL_STATUS_LABELS.get(value, value or "sem situação")


def format_date(value: datetime | None) -> str:
    return value.strftime("%Y-%m-%d %H:%M UTC") if value is not None else "sem data"


def source_date(source: SourceFile) -> str:
    date = format_date(source.collected_at)
    return f"{date} ({STALE_MARK})" if source.stale else date


def severity_summary(report: ExposureReport) -> str:
    counts = report.severity_counts()
    return ", ".join(f"{severity.label} {counts[severity]}" for severity in ORDERED_SEVERITIES)


def asset_summary(report: ExposureReport) -> str:
    counts = report.inventory.counts()
    parts = [f"{kind.short_label} {counts[kind]}" for kind in ORDERED_KINDS if counts[kind]]
    return ", ".join(parts) or "nenhum"


def skip_counts(skipped: tuple[SkippedFile, ...]) -> list[tuple[SkipReason, int]]:
    counter = Counter(item.reason for item in skipped)
    return [(reason, counter[reason]) for reason in SkipReason if counter[reason]]


def skip_summary(skipped: tuple[SkippedFile, ...]) -> str:
    return ", ".join(f"{total} {reason.label}" for reason, total in skip_counts(skipped)) or "nenhum"


def tools_summary(report: ExposureReport) -> str:
    counter = Counter(source.tool_name for source in report.sources)
    return ", ".join(f"{name} ({total})" for name, total in sorted(counter.items())) or "nenhuma"


def stale_summary(report: ExposureReport) -> str:
    stale = report.stale_sources()
    if not stale:
        return f"nenhum (limite de {report.plan.max_age_days} dias)"
    return f"{', '.join(source.label for source in stale)} (mais de {report.plan.max_age_days} dias)"


def source_labels(report: ExposureReport, indexes: tuple[int, ...]) -> str:
    labels = []
    for index in indexes:
        source = report.source(index)
        if source is not None:
            labels.append(f"{source.label} ({STALE_MARK})" if source.stale else source.label)
    return ", ".join(labels)


def output_description(plan: ReportPlan) -> str:
    if plan.output_dir is None:
        return "só o resumo na saída padrão, sem arquivo"
    return f"relatório Markdown novo em {plan.output_display} (permissão 0600, sem sobrescrever)"


def observations(report: ExposureReport) -> list[str]:
    notes = list(report.notes)
    if report.hidden_by_severity:
        notes.append(
            f"{report.hidden_by_severity} achado(s) abaixo da severidade mínima ({report.plan.min_severity.label}) "
            "ficaram fora das listas"
        )
    if report.omitted_findings:
        notes.append(f"{report.omitted_findings} achado(s) além do limite de {report.plan.limits.max_findings}")
    if report.inventory.omitted:
        notes.append(f"{report.inventory.omitted} ativo(s) além do limite de {report.plan.limits.max_assets}")
    if report.budget_exhausted:
        notes.append("O tempo máximo acabou antes de ler todos os arquivos")
    if report.interrupted:
        notes.append("Execução interrompida: o resultado cobre só os arquivos lidos até então")
    if report.written is not None and report.written.error:
        notes.append(f"Relatório Markdown não gravado: {report.written.error}")
    if report.plan.other_files:
        notes.append(f"{report.plan.other_files} arquivo(s) sem extensão .json foram ignorados")
    return notes

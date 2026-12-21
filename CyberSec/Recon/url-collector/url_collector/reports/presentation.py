from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import TypeVar

from url_collector.domain.intake import Discard, IntakeSummary
from url_collector.domain.organization import OrganizedUrl
from url_collector.domain.result import CollectionPlan, CollectionResult, SourceReport, SourceStatus
from url_collector.domain.text import printable

Item = TypeVar("Item")

NO_TRAFFIC = "nenhum, só leitura do arquivo local"
PASSIVE_TRAFFIC = "passivo: uma consulta HTTPS à Wayback Machine (web.archive.org, terceiros); o alvo não é contatado"
AUTHORIZATION = "Caminhos de interesse são pistas para teste autorizado, não vulnerabilidades confirmadas."
MASK_NOTE = "Valores de parâmetros sensíveis aparecem como *** e nunca são mostrados."
DISPLAY_URL_LENGTH = 200
SOURCE_STATUS_LABELS = {
    SourceStatus.OK: "ok",
    SourceStatus.TRUNCATED: "parcial",
    SourceStatus.FAILED: "falhou",
    SourceStatus.INTERRUPTED: "interrompida",
    SourceStatus.SKIPPED: "ignorada",
}
STATUS_LABELS = {
    "interrupted": "interrompido, resultado parcial",
    "failed": "nenhuma URL obtida",
    "partial": "parcial, alguma fonte falhou ou foi limitada",
    "ok": "concluído",
}


def number(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def traffic(plan: CollectionPlan) -> str:
    return PASSIVE_TRAFFIC if plan.uses_network else NO_TRAFFIC


def scope_label(plan: CollectionPlan) -> str:
    return plan.scope.label if plan.scope is not None else "sem filtro de domínio"


def status(result: CollectionResult) -> str:
    if result.interrupted:
        return "interrupted"
    if not result.succeeded:
        return "failed"
    return "partial" if result.degraded else "ok"


def status_label(result: CollectionResult) -> str:
    return STATUS_LABELS[status(result)]


def display_url(url: str, max_length: int = DISPLAY_URL_LENGTH) -> str:
    return printable(url, max_length)


def source_summary(report: SourceReport) -> str:
    label = report.kind.label
    if report.status in {SourceStatus.FAILED, SourceStatus.INTERRUPTED, SourceStatus.SKIPPED}:
        reason = f" ({printable(report.detail, 300)})" if report.detail else ""
        return f"{label}: {SOURCE_STATUS_LABELS[report.status]}{reason}"
    text = f"{label}: {number(report.candidates)} candidata(s), {number(report.accepted)} nova(s)"
    return text if report.status is SourceStatus.OK else f"{text}, {SOURCE_STATUS_LABELS[report.status]}"


def discard_summary(intake: IntakeSummary) -> str:
    return ", ".join(f"{number(total)} {reason.label}" for reason, total in intake.discarded)


def reasons(entry: OrganizedUrl) -> str:
    return ", ".join(interest.label for interest in entry.interests)


def observations(result: CollectionResult) -> tuple[str, ...]:
    rows = [
        f"{report.kind.label}: {printable(report.detail, 300)}"
        for report in result.sources
        if report.detail and report.status in {SourceStatus.OK, SourceStatus.TRUNCATED}
    ]
    if result.intake.credentials_removed:
        rows.append(
            f"{number(result.intake.credentials_removed)} URL(s) traziam usuário ou senha embutidos; "
            "as credenciais foram removidas e não aparecem em nenhuma saída"
        )
    over_limit = result.intake.count(Discard.OVER_LIMIT)
    if over_limit:
        rows.append(f"{number(over_limit)} URL(s) além do limite de {number(result.plan.max_urls)} foram ignoradas")
    if result.organization.masked_urls:
        rows.append(f"{number(result.organization.masked_urls)} URL(s) com valor sensível mascarado. {MASK_NOTE}")
    if result.export is not None and result.export.error:
        rows.append(f"Exportação: {printable(result.export.error, 300)}")
    rows.extend(result.plan.notes)
    return tuple(rows)


def budgeted(items: Iterable[Item], measure: Callable[[Item], int], budget: int, max_items: int) -> list[Item]:
    chosen: list[Item] = []
    used = 0
    for item in items:
        size = measure(item)
        if len(chosen) >= max_items or used + size > budget:
            break
        chosen.append(item)
        used += size
    return chosen

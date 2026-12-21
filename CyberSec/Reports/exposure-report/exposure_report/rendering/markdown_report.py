from __future__ import annotations

from collections.abc import Iterable, Sequence

from exposure_report import TOOL_NAME, TOOL_VERSION
from exposure_report.domain.assets import ORDERED_KINDS, AssetKind
from exposure_report.domain.extraction import ToolSection
from exposure_report.domain.findings import Finding
from exposure_report.domain.report import ExposureReport
from exposure_report.domain.severity import ORDERED_SEVERITIES, Severity
from exposure_report.domain.sources import SkippedFile
from exposure_report.rendering.markdown_escape import markdown_text
from exposure_report.rendering.presentation import (
    DISCLAIMER,
    asset_summary,
    format_date,
    observations,
    severity_summary,
    skip_counts,
    source_date,
    source_labels,
    stale_summary,
    status_label,
    tool_status_label,
    tools_summary,
)

MAX_HIGHLIGHTED = 5
MAX_SKIPPED_ROWS = 200
MAX_CLOSING_NOTES = 50
CLOSING_RESERVE = 4_096
TRUNCATED = (
    "Relatório encurtado pelo limite de tamanho: {omitted} linha(s) omitida(s). "
    "Use a saída JSON ou filtre por severidade."
)
LIMITATIONS = (
    "O relatório só consolida o que as ferramentas já registraram nos arquivos JSON; ele não acessa a rede, não "
    "confirma vulnerabilidades e não testa nenhum ativo.",
    "A severidade vem da ferramenta de origem quando ela declara uma (achados do ATROX Recon e do Metadata Extractor, "
    "pontos de atenção do Port Inventory); nos demais casos segue o mapeamento conservador descrito no "
    "README.",
    "URLs de interesse vêm de listas e arquivos (por exemplo, a Wayback Machine): podem não existir mais.",
    "Resultados com data anterior ao limite de idade ficam marcados como antigos e podem não refletir o estado atual.",
    "Valores já mascarados pelas ferramentas (`***`, `[REDACTED]`) continuam mascarados; o relatório nunca "
    "recupera o valor original.",
    "No Markdown, `://` aparece como `[:]//`, pontos entre letras como `[.]` e `@` como `[@]`, para que nenhum texto "
    "vindo das ferramentas vire link, imagem ou HTML ao ser renderizado.",
)
METHODOLOGY = (
    "Leitura somente local da pasta de entrada, sem seguir links simbólicos, com limite de profundidade, de "
    "quantidade, de tamanho por arquivo e de tempo.",
    "Cada arquivo é reconhecido por `tool.id` e `schema_version`; arquivos de plano (`--plan`), inválidos, "
    "repetidos ou de ferramentas não suportadas viram observação e não entram na consolidação.",
    "Ativos iguais vindos de fontes diferentes são unidos, com a lista de fontes; achados iguais também.",
    "Todo texto vindo dos JSON é tratado como dado não confiável: caracteres de controle e a sintaxe de Markdown e "
    "HTML são escapados antes de entrar no relatório.",
    "A data de cada fonte é a de término (`finished_at`) ou de início (`started_at`) registrada no JSON.",
)


class _Lines:
    def __init__(self, max_bytes: int) -> None:
        self._max_bytes = max_bytes
        self._lines: list[str] = []
        self._used = 0
        self.omitted = 0

    def add(self, *lines: str) -> None:
        for line in lines:
            size = len(line.encode("utf-8")) + 1
            if self.omitted or self._used + size > self._max_bytes:
                self.omitted += 1
                continue
            self._lines.append(line)
            self._used += size

    def text(self, closing: Sequence[str]) -> str:
        notice = [f"> {TRUNCATED.format(omitted=self.omitted)}", ""] if self.omitted else []
        return "\n".join([*self._lines, *notice, *closing]).rstrip("\n") + "\n"


def render_markdown(report: ExposureReport) -> str:
    closing = _closing(report)
    reserved = sum(len(line.encode("utf-8")) + 1 for line in closing) + CLOSING_RESERVE
    lines = _Lines(report.plan.limits.max_report_bytes - reserved)
    _header(report, lines)
    _summary(report, lines)
    _scope(report, lines)
    _inventory(report, lines)
    _findings(report, lines)
    _sections(report, lines)
    return lines.text(closing)


def _header(report: ExposureReport, lines: _Lines) -> None:
    lines.add(
        f"# {markdown_text(report.plan.title, 200)}",
        "",
        f"Gerado em {format_date(report.started_at)} pelo {TOOL_NAME} {TOOL_VERSION}. "
        f"Situação: {status_label(report)}.",
        "",
        f"> {DISCLAIMER}",
        "",
    )


def _summary(report: ExposureReport, lines: _Lines) -> None:
    lines.add(
        "## 1. Sumário executivo",
        "",
        f"- Fontes reconhecidas: {len(report.sources)} arquivo(s) de {tools_summary(report)}.",
        f"- Arquivos ignorados: {len(report.skipped)}.",
        f"- Ativos inventariados: {len(report.inventory.entries)} ({asset_summary(report)}).",
        f"- Achados por severidade: {severity_summary(report)}.",
        f"- Severidade mínima exibida: {report.plan.min_severity.label}.",
        f"- Resultados antigos: {stale_summary(report)}.",
        "",
    )
    highlighted = report.visible_findings[:MAX_HIGHLIGHTED]
    if highlighted:
        lines.add("Pontos que pedem revisão primeiro:", "")
        lines.add(
            *(
                f"{position}. Severidade {finding.severity.label}: {markdown_text(finding.title)}, em "
                f"{markdown_text(finding.asset, 120)} ({source_labels(report, finding.sources)})"
                for position, finding in enumerate(highlighted, start=1)
            )
        )
        lines.add("")
    else:
        lines.add("Nenhum achado na severidade mínima escolhida.", "")


def _scope(report: ExposureReport, lines: _Lines) -> None:
    plan = report.plan
    lines.add(
        "## 2. Escopo e fontes",
        "",
        f"Pasta lida: {markdown_text(plan.input_display)} (até {plan.limits.max_files} arquivos JSON, "
        f"{plan.limits.max_depth} nível(is) de subpasta, {plan.limits.max_file_bytes // 1_048_576} MiB por arquivo). "
        f"Resultados com mais de {plan.max_age_days} dias são marcados como antigos.",
        "",
    )
    if report.sources:
        lines.add(
            "| Fonte | Arquivo | Ferramenta | Versão | Alvo | Situação na ferramenta | Data da coleta |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        )
        lines.add(
            *(
                f"| {source.label} | {markdown_text(source.display, 160)} | {markdown_text(source.tool_name)} | "
                f"{markdown_text(source.tool_version, 40)} | {markdown_text(source.target, 160)} | "
                f"{markdown_text(tool_status_label(source.status), 60)} | {source_date(source)} |"
                for source in report.sources
            )
        )
        lines.add("")
    else:
        lines.add("Nenhum arquivo foi reconhecido como resultado de uma ferramenta suportada.", "")
    if report.skipped:
        lines.add("Arquivos ignorados:", "", "| Arquivo | Motivo |", "| --- | --- |")
        lines.add(*(_skipped_row(item) for item in report.skipped[:MAX_SKIPPED_ROWS]))
        lines.add("")
        if len(report.skipped) > MAX_SKIPPED_ROWS:
            totals = ", ".join(f"{reason.label}: {total}" for reason, total in skip_counts(report.skipped))
            lines.add(f"Total de ignorados por motivo: {markdown_text(totals, 1_000)}.", "")


def _skipped_row(item: SkippedFile) -> str:
    reason = f"{item.reason.label} ({item.detail})" if item.detail else item.reason.label
    return f"| {markdown_text(item.display, 160)} | {markdown_text(reason)} |"


def _inventory(report: ExposureReport, lines: _Lines) -> None:
    lines.add("## 3. Inventário de ativos", "")
    if not report.inventory.entries:
        lines.add("Nenhum ativo encontrado nas fontes.", "")
        return
    for kind in ORDERED_KINDS:
        entries = report.inventory.of_kind(kind)
        if not entries:
            continue
        lines.add(f"### {kind.label} ({len(entries)})", "", *_asset_header(kind))
        lines.add(
            *(
                f"| {markdown_text(entry.value, _value_length(kind))} | "
                f"{markdown_text('; '.join(entry.details), 400)} | {source_labels(report, entry.sources)} |"
                for entry in entries
            )
        )
        lines.add("")
    if report.inventory.omitted:
        lines.add(f"{report.inventory.omitted} ativo(s) ficaram fora do inventário pelo limite.", "")


def _asset_header(kind: AssetKind) -> tuple[str, str]:
    column = {AssetKind.DOCUMENT: "Arquivo", AssetKind.URL: "URL", AssetKind.SERVICE: "Endereço e porta"}
    return f"| {column.get(kind, 'Valor')} | Detalhe | Fontes |", "| --- | --- | --- |"


def _value_length(kind: AssetKind) -> int:
    return 400 if kind is AssetKind.URL else 200


def _findings(report: ExposureReport, lines: _Lines) -> None:
    lines.add("## 4. Achados por severidade", "")
    visible = report.visible_findings
    if not visible:
        lines.add("Nenhum achado na severidade mínima escolhida.", "")
    number = 0
    for severity in ORDERED_SEVERITIES:
        group = [finding for finding in visible if finding.severity is severity]
        if not group:
            continue
        lines.add(f"### Severidade {severity.label} ({len(group)})", "")
        for finding in group:
            number += 1
            lines.add(*_finding_lines(report, number, finding))
    if report.hidden_by_severity:
        lines.add(
            f"{report.hidden_by_severity} achado(s) abaixo da severidade {report.plan.min_severity.label} "
            "não foram listados.",
            "",
        )


def _finding_lines(report: ExposureReport, number: int, finding: Finding) -> Sequence[str]:
    return (
        f"#### A{number}. {markdown_text(finding.title)}",
        "",
        f"- Ativo: {markdown_text(finding.asset, 400)}",
        f"- Categoria: {finding.category.label}",
        f"- Severidade: {finding.severity.label} ({finding.basis.label})",
        f"- Fonte: {source_labels(report, finding.sources)}",
        f"- Evidência: {markdown_text(finding.evidence, 700) or 'não informada'}",
        f"- Recomendação: {markdown_text(finding.recommendation, 400)}",
        "",
    )


def _sections(report: ExposureReport, lines: _Lines) -> None:
    lines.add("## 5. Seção por ferramenta", "")
    if not report.sections:
        lines.add("Nenhuma ferramenta reconhecida.", "")
    for section in report.sections:
        lines.add(*_section_lines(report, section))


def _section_lines(report: ExposureReport, section: ToolSection) -> Iterable[str]:
    source = report.source(section.source)
    label = source.label if source is not None else "?"
    counts = _section_counts(report, section.source)
    yield f"### {markdown_text(section.tool_name)} ({label})"
    yield ""
    yield f"- Alvo: {markdown_text(section.target, 300) or 'não informado'}"
    yield f"- Situação na ferramenta: {markdown_text(tool_status_label(section.status), 60)}"
    if source is not None:
        yield f"- Data da coleta: {source_date(source)}"
    yield f"- Achados desta fonte: {counts}"
    yield from (f"- {markdown_text(line, 500)}" for line in section.highlights)
    yield from (f"- Observação da ferramenta: {markdown_text(note, 500)}" for note in section.notes)
    yield ""


def _section_counts(report: ExposureReport, source: int) -> str:
    related = [finding for finding in report.findings if source in finding.sources]
    totals = {severity: sum(1 for item in related if item.severity is severity) for severity in Severity}
    return ", ".join(f"{severity.label} {totals[severity]}" for severity in ORDERED_SEVERITIES)


def _closing(report: ExposureReport) -> list[str]:
    notes = observations(report)[:MAX_CLOSING_NOTES]
    return [
        "## 6. Limitações",
        "",
        *(f"- {item}" for item in LIMITATIONS),
        *(f"- {markdown_text(note, 500)}" for note in notes),
        "",
        "## 7. Metodologia",
        "",
        *(f"- {item}" for item in METHODOLOGY),
        f"- Severidade mínima: {report.plan.min_severity.label}; idade máxima: {report.plan.max_age_days} dias; "
        f"tempo de geração: {report.duration_seconds:.2f} s.",
        "- Tráfego de rede: nenhum.",
    ]

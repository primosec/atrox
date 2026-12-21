from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime

from exposure_report.application.consolidation import merge_findings
from exposure_report.application.contracts import Clock, JsonDirectory, ReportRenderer, ReportWriter, ToolReader
from exposure_report.application.documents import RejectedDocumentError, load_document
from exposure_report.application.options import ReportOptions
from exposure_report.application.planner import build_plan
from exposure_report.application.recognition import recognize
from exposure_report.domain.errors import FileReadError, ReportWriteError
from exposure_report.domain.extraction import Extraction, ToolSection
from exposure_report.domain.findings import Finding
from exposure_report.domain.freshness import is_future, is_stale, parse_timestamp
from exposure_report.domain.inventory import InventoryBuilder
from exposure_report.domain.report import ExposureReport, PlannedFile, ReportPlan, WrittenReport
from exposure_report.domain.sources import SkippedFile, SkipReason, SourceFile

REPORT_STEM = "relatorio-exposicao"
NOTHING_TO_WRITE = "nenhuma fonte reconhecida; o relatório Markdown não foi criado"
UNKNOWN_DATE = "sem data de coleta no JSON: não dá para saber se o resultado é antigo"
FUTURE_DATE = "data de coleta no futuro: confira o relógio de quem gerou o arquivo"


@dataclass(slots=True)
class _Collected:
    sources: list[SourceFile] = field(default_factory=list)
    skipped: list[SkippedFile] = field(default_factory=list)
    sections: list[ToolSection] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    digests: dict[str, str] = field(default_factory=dict)
    bytes_read: int = 0
    interrupted: bool = False
    budget_exhausted: bool = False


class ExposureReportService:
    def __init__(
        self,
        directory: JsonDirectory,
        writer: ReportWriter,
        readers: Mapping[str, ToolReader],
        renderer: ReportRenderer,
        clock: Clock,
    ) -> None:
        self._directory = directory
        self._writer = writer
        self._readers = dict(readers)
        self._renderer = renderer
        self._clock = clock

    def plan(self, options: ReportOptions) -> ReportPlan:
        return build_plan(options, self._directory, self._writer)

    def build(self, options: ReportOptions) -> ExposureReport:
        plan = self.plan(options)
        started = self._clock.now()
        deadline = self._clock.monotonic() + plan.limits.budget_seconds
        collected = _Collected(skipped=list(plan.skipped))
        inventory = InventoryBuilder(plan.limits.max_assets)
        for position, item in enumerate(plan.files):
            if self._clock.monotonic() > deadline:
                collected.budget_exhausted = True
                collected.skipped.extend(SkippedFile(rest.display, SkipReason.BUDGET) for rest in plan.files[position:])
                break
            try:
                self._consume(item, plan, started, collected, inventory)
            except KeyboardInterrupt:
                collected.interrupted = True
                collected.skipped.extend(
                    SkippedFile(rest.display, SkipReason.INTERRUPTED) for rest in plan.files[position:]
                )
                break
        findings, omitted = merge_findings(collected.findings, plan.limits.max_findings)
        report = ExposureReport(
            plan=plan,
            started_at=started,
            finished_at=self._clock.now(),
            sources=tuple(collected.sources),
            skipped=tuple(collected.skipped),
            inventory=inventory.build(),
            findings=findings,
            sections=tuple(collected.sections),
            omitted_findings=omitted,
            interrupted=collected.interrupted,
            budget_exhausted=collected.budget_exhausted,
            notes=_date_notes(collected.sources, started),
        )
        if plan.output_dir is None:
            return report
        return replace(report, written=self._write(report))

    def _consume(
        self,
        item: PlannedFile,
        plan: ReportPlan,
        started: datetime,
        collected: _Collected,
        inventory: InventoryBuilder,
    ) -> None:
        limits = plan.limits
        if item.size > limits.max_file_bytes:
            collected.skipped.append(SkippedFile(item.display, SkipReason.TOO_LARGE))
            return
        if collected.bytes_read + item.size > limits.max_total_bytes:
            collected.skipped.append(SkippedFile(item.display, SkipReason.TOTAL_LIMIT))
            return
        try:
            content = self._directory.read(item.path, max_bytes=limits.max_file_bytes)
        except FileReadError as error:
            collected.skipped.append(SkippedFile(item.display, SkipReason.UNREADABLE, str(error)))
            return
        if len(content.data) > limits.max_file_bytes:
            collected.skipped.append(SkippedFile(item.display, SkipReason.TOO_LARGE))
            return
        collected.bytes_read += len(content.data)
        digest = hashlib.sha256(content.data).hexdigest()
        if digest in collected.digests:
            collected.skipped.append(SkippedFile(item.display, SkipReason.DUPLICATE, collected.digests[digest]))
            return
        collected.digests[digest] = item.display
        try:
            document = load_document(content.data, max_depth=limits.max_json_depth)
            recognized = recognize(document, self._readers)
        except RejectedDocumentError as rejection:
            collected.skipped.append(SkippedFile(item.display, rejection.reason, rejection.detail))
            return
        index = len(collected.sources) + 1
        extraction = recognized.reader.read(document, index)
        collected_at = _collected_at(document)
        collected.sources.append(
            SourceFile(
                index=index,
                display=item.display,
                tool_id=recognized.reader.tool_id,
                tool_name=recognized.reader.tool_name,
                tool_version=recognized.tool_version,
                schema_version=recognized.schema_version,
                status=extraction.status,
                target=extraction.target,
                collected_at=collected_at,
                stale=is_stale(collected_at, started, plan.max_age_days),
                size=len(content.data),
                sha256=digest,
            )
        )
        _absorb(extraction, collected, inventory)

    def _write(self, report: ExposureReport) -> WrittenReport:
        directory = report.plan.output_dir
        if directory is None or not report.sources:
            return WrittenReport(error=NOTHING_TO_WRITE)
        content = self._renderer(report)
        try:
            path = self._writer.write(directory, f"{REPORT_STEM}-{report.started_at:%Y%m%d-%H%M%S}", content)
        except ReportWriteError as error:
            return WrittenReport(error=str(error))
        return WrittenReport(path=str(path), size=len(content.encode("utf-8")))


def _absorb(extraction: Extraction, collected: _Collected, inventory: InventoryBuilder) -> None:
    inventory.add_all(extraction.assets)
    collected.findings.extend(extraction.findings)
    collected.sections.append(extraction.section)


def _collected_at(document: Mapping[str, object]) -> datetime | None:
    for key in ("finished_at", "started_at"):
        value = document.get(key)
        if isinstance(value, str):
            parsed = parse_timestamp(value)
            if parsed is not None:
                return parsed
    return None


def _date_notes(sources: list[SourceFile], now: datetime) -> tuple[str, ...]:
    notes: list[str] = []
    for source in sources:
        if source.collected_at is None:
            notes.append(f"{source.label} ({source.display}): {UNKNOWN_DATE}")
        elif is_future(source.collected_at, now):
            notes.append(f"{source.label} ({source.display}): {FUTURE_DATE}")
    return tuple(notes)

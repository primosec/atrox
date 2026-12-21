from __future__ import annotations

from datetime import datetime
from pathlib import Path

from url_collector.application.contracts import ArchiveSource, Clock, ExportWriter, TextFileReader
from url_collector.application.options import MAX_CANDIDATES_PER_SOURCE, CollectionOptions
from url_collector.application.planner import build_plan
from url_collector.domain.errors import ExportError, SourceError
from url_collector.domain.extraction import extract_candidates
from url_collector.domain.intake import UrlIntake
from url_collector.domain.organization import Organization, organize
from url_collector.domain.result import (
    CollectionPlan,
    CollectionResult,
    ExportReport,
    PlannedSource,
    SourceKind,
    SourceReport,
    SourceStatus,
)

FILE_TRUNCATED = "arquivo maior que o limite de leitura: só o início foi analisado"
CANDIDATES_TRUNCATED = "candidatas demais: o restante do texto foi ignorado"
ARCHIVE_TRUNCATED = "resposta acima do limite de bytes: só o início foi usado"
NOTHING_TO_EXPORT = "nenhuma URL para exportar; o arquivo não foi criado"


class CollectorService:
    def __init__(self, reader: TextFileReader, archive: ArchiveSource, exporter: ExportWriter, clock: Clock) -> None:
        self._reader = reader
        self._archive = archive
        self._exporter = exporter
        self._clock = clock

    def plan(self, options: CollectionOptions) -> CollectionPlan:
        return build_plan(options, self._reader, self._archive, self._exporter)

    def collect(self, options: CollectionOptions) -> CollectionResult:
        plan = self.plan(options)
        started = self._clock.now()
        intake = UrlIntake(plan.scope, plan.max_urls)
        reports: list[SourceReport] = []
        interrupted = False
        for position, source in enumerate(plan.sources):
            try:
                reports.append(self._gather(source, plan, intake))
            except KeyboardInterrupt:
                interrupted = True
                reports.extend(
                    SourceReport(pending.kind, pending.location, SourceStatus.INTERRUPTED)
                    for pending in plan.sources[position:]
                )
                break
        organization = organize(intake.urls)
        export = self._export(plan, organization, started) if plan.export_dir is not None else None
        return CollectionResult(
            plan=plan,
            started_at=started,
            finished_at=self._clock.now(),
            sources=tuple(reports),
            intake=intake.summary(),
            organization=organization,
            interrupted=interrupted,
            export=export,
        )

    def _gather(self, source: PlannedSource, plan: CollectionPlan, intake: UrlIntake) -> SourceReport:
        if source.kind is SourceKind.FILE:
            return self._from_file(source, plan, intake)
        return self._from_archive(source, plan, intake)

    def _from_file(self, source: PlannedSource, plan: CollectionPlan, intake: UrlIntake) -> SourceReport:
        content = self._reader.read(Path(source.location), max_bytes=plan.max_input_bytes)
        extraction = extract_candidates(content.text, MAX_CANDIDATES_PER_SOURCE)
        accepted = intake.add_all(extraction.candidates)
        notes = [
            note
            for note, applies in ((FILE_TRUNCATED, content.truncated), (CANDIDATES_TRUNCATED, extraction.truncated))
            if applies
        ]
        return SourceReport(
            kind=source.kind,
            location=source.location,
            status=SourceStatus.TRUNCATED if notes else SourceStatus.OK,
            candidates=len(extraction.candidates),
            accepted=accepted,
            detail="; ".join(notes),
        )

    def _from_archive(self, source: PlannedSource, plan: CollectionPlan, intake: UrlIntake) -> SourceReport:
        if plan.scope is None:
            return SourceReport(source.kind, source.location, SourceStatus.SKIPPED, detail="sem domínio")
        try:
            batch = self._archive.collect(plan.scope, limit=plan.wayback_limit, timeout=plan.wayback_timeout)
        except SourceError as error:
            return SourceReport(source.kind, source.location, SourceStatus.FAILED, detail=str(error))
        accepted = intake.add_all(batch.lines)
        notes = [ARCHIVE_TRUNCATED] if batch.truncated else []
        if len(batch.lines) >= plan.wayback_limit:
            notes.append(f"o limite de {plan.wayback_limit} linhas foi atingido; pode haver mais URLs arquivadas")
        return SourceReport(
            kind=source.kind,
            location=batch.url,
            status=SourceStatus.TRUNCATED if batch.truncated else SourceStatus.OK,
            candidates=len(batch.lines),
            accepted=accepted,
            detail="; ".join(notes),
        )

    def _export(self, plan: CollectionPlan, organization: Organization, started: datetime) -> ExportReport:
        directory = plan.export_dir
        if directory is None or not organization.entries:
            return ExportReport(error=NOTHING_TO_EXPORT)
        try:
            path = self._exporter.write(directory, export_stem(plan, started), organization.urls)
        except ExportError as error:
            return ExportReport(error=str(error))
        return ExportReport(path=str(path), urls=len(organization.entries))


def export_stem(plan: CollectionPlan, started: datetime) -> str:
    label = plan.scope.domain if plan.scope is not None else "sem-escopo"
    return f"urls-{label}-{started:%Y%m%d-%H%M%S}"

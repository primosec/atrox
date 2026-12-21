from __future__ import annotations

from pathlib import Path

from metadata_extractor.application.analyzer import FileAnalyzer
from metadata_extractor.application.contracts import Clock, FileSystem, MetadataReader
from metadata_extractor.application.options import ExtractionOptions
from metadata_extractor.application.planner import build_plan
from metadata_extractor.domain.report import (
    ExtractionPlan,
    ExtractionResult,
    FileReport,
    PlannedAction,
    TargetKind,
)


class ExtractionService:
    def __init__(self, files: FileSystem, reader: MetadataReader, clock: Clock) -> None:
        self._files = files
        self._analyzer = FileAnalyzer(files, reader)
        self._clock = clock

    def plan(
        self, target: Path | str, options: ExtractionOptions | None = None, expected: TargetKind | None = None
    ) -> ExtractionPlan:
        chosen = options or ExtractionOptions()
        return build_plan(self._files, Path(target), chosen.limits, expected)

    def extract(
        self, target: Path | str, options: ExtractionOptions | None = None, expected: TargetKind | None = None
    ) -> ExtractionResult:
        plan = self.plan(target, options, expected)
        return self.run(plan)

    def run(self, plan: ExtractionPlan) -> ExtractionResult:
        started = self._clock.now()
        deadline = self._clock.monotonic() + plan.limits.budget_seconds
        reports: list[FileReport] = []
        bytes_read = 0
        out_of_time = out_of_bytes = interrupted = False
        try:
            for planned in plan.files:
                if self._clock.monotonic() >= deadline:
                    out_of_time = True
                    break
                cost = planned.size if planned.action is PlannedAction.READ else 0
                if bytes_read + cost > plan.limits.max_total_bytes:
                    out_of_bytes = True
                    break
                reports.append(self._analyzer.analyze(planned, plan.limits.max_size_bytes))
                bytes_read += cost
        except KeyboardInterrupt:
            interrupted = True
        return ExtractionResult(
            plan=plan,
            started_at=started,
            finished_at=self._clock.now(),
            files=tuple(reports),
            interrupted=interrupted,
            out_of_time=out_of_time,
            out_of_bytes=out_of_bytes,
        )

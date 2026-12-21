from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from exposure_report.domain.extraction import ToolSection
from exposure_report.domain.findings import Finding
from exposure_report.domain.inventory import Inventory
from exposure_report.domain.severity import ORDERED_SEVERITIES, Severity
from exposure_report.domain.sources import SkippedFile, SkipReason, SourceFile


@dataclass(frozen=True, slots=True)
class PlannedFile:
    path: Path
    display: str
    size: int


@dataclass(frozen=True, slots=True)
class ReportLimits:
    max_files: int
    max_depth: int
    max_file_bytes: int
    max_total_bytes: int
    max_entries: int
    max_json_depth: int
    max_assets: int
    max_findings: int
    max_report_bytes: int
    budget_seconds: float


@dataclass(frozen=True, slots=True)
class ReportPlan:
    input_dir: Path
    input_display: str
    files: tuple[PlannedFile, ...]
    skipped: tuple[SkippedFile, ...]
    other_files: int
    output_dir: Path | None
    output_display: str
    title: str
    min_severity: Severity
    max_age_days: int
    limits: ReportLimits

    @property
    def bytes_to_read(self) -> int:
        return sum(item.size for item in self.files)


@dataclass(frozen=True, slots=True)
class WrittenReport:
    path: str = ""
    size: int = 0
    error: str = ""

    @property
    def succeeded(self) -> bool:
        return bool(self.path) and not self.error


@dataclass(frozen=True, slots=True)
class ExposureReport:
    plan: ReportPlan
    started_at: datetime
    finished_at: datetime
    sources: tuple[SourceFile, ...]
    skipped: tuple[SkippedFile, ...]
    inventory: Inventory
    findings: tuple[Finding, ...]
    sections: tuple[ToolSection, ...]
    omitted_findings: int = 0
    interrupted: bool = False
    budget_exhausted: bool = False
    written: WrittenReport | None = None
    notes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def duration_seconds(self) -> float:
        return max(0.0, (self.finished_at - self.started_at).total_seconds())

    @property
    def succeeded(self) -> bool:
        return bool(self.sources)

    @property
    def partial(self) -> bool:
        limited = {SkipReason.FILE_LIMIT, SkipReason.ENTRY_LIMIT, SkipReason.TOTAL_LIMIT, SkipReason.BUDGET}
        write_failed = self.written is not None and not self.written.succeeded
        return (
            self.budget_exhausted
            or write_failed
            or self.omitted_findings > 0
            or self.inventory.omitted > 0
            or any(item.reason in limited for item in self.skipped)
        )

    @property
    def visible_findings(self) -> tuple[Finding, ...]:
        minimum = self.plan.min_severity
        return tuple(finding for finding in self.findings if finding.severity.at_least(minimum))

    @property
    def hidden_by_severity(self) -> int:
        return len(self.findings) - len(self.visible_findings)

    def severity_counts(self) -> dict[Severity, int]:
        return {
            severity: sum(1 for item in self.findings if item.severity is severity) for severity in ORDERED_SEVERITIES
        }

    def source(self, index: int) -> SourceFile | None:
        return next((item for item in self.sources if item.index == index), None)

    def stale_sources(self) -> tuple[SourceFile, ...]:
        return tuple(item for item in self.sources if item.stale)

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path

from url_collector.domain.hosts import DomainScope
from url_collector.domain.intake import IntakeSummary
from url_collector.domain.organization import Organization


class SourceKind(Enum):
    FILE = "file"
    WAYBACK = "wayback"

    @property
    def label(self) -> str:
        return "arquivo local" if self is SourceKind.FILE else "Wayback Machine"


class SourceStatus(Enum):
    OK = "ok"
    TRUNCATED = "truncated"
    FAILED = "failed"
    INTERRUPTED = "interrupted"
    SKIPPED = "skipped"


@dataclass(frozen=True, slots=True)
class PlannedSource:
    kind: SourceKind
    location: str


@dataclass(frozen=True, slots=True)
class CollectionPlan:
    sources: tuple[PlannedSource, ...]
    scope: DomainScope | None
    max_input_bytes: int
    max_urls: int
    wayback_limit: int
    wayback_timeout: int
    export_dir: Path | None = None
    notes: tuple[str, ...] = ()

    @property
    def uses_network(self) -> bool:
        return any(source.kind is SourceKind.WAYBACK for source in self.sources)


@dataclass(frozen=True, slots=True)
class SourceReport:
    kind: SourceKind
    location: str
    status: SourceStatus
    candidates: int = 0
    accepted: int = 0
    detail: str = ""


@dataclass(frozen=True, slots=True)
class ExportReport:
    path: str = ""
    urls: int = 0
    error: str = ""

    @property
    def succeeded(self) -> bool:
        return bool(self.path) and not self.error


@dataclass(frozen=True, slots=True)
class CollectionResult:
    plan: CollectionPlan
    started_at: datetime
    finished_at: datetime
    sources: tuple[SourceReport, ...] = ()
    intake: IntakeSummary = field(default_factory=IntakeSummary)
    organization: Organization = field(default_factory=Organization)
    interrupted: bool = False
    export: ExportReport | None = None

    @property
    def succeeded(self) -> bool:
        return bool(self.organization.entries)

    @property
    def degraded(self) -> bool:
        return any(source.status is not SourceStatus.OK for source in self.sources)

    @property
    def duration_seconds(self) -> float:
        return max(0.0, (self.finished_at - self.started_at).total_seconds())

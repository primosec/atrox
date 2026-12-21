from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from pathlib import Path

from metadata_extractor.domain.fields import FieldCategory, GpsPosition, MetadataField
from metadata_extractor.domain.file_types import FileType, extension_mismatch
from metadata_extractor.domain.privacy import Finding, Severity


class TargetKind(StrEnum):
    FILE = "file"
    DIRECTORY = "directory"

    @property
    def label(self) -> str:
        return "arquivo" if self is TargetKind.FILE else "pasta"


class PlannedAction(StrEnum):
    READ = "read"
    TOO_LARGE = "too_large"

    @property
    def label(self) -> str:
        return "será lido" if self is PlannedAction.READ else "acima do limite: só tipo e tamanho"


class SkipReason(StrEnum):
    SYMLINK = "symlink"
    SPECIAL = "special"
    DEPTH = "depth"
    FILE_LIMIT = "file_limit"
    ENTRY_LIMIT = "entry_limit"
    UNREADABLE_DIRECTORY = "unreadable_directory"

    @property
    def label(self) -> str:
        return _SKIP_LABELS[self]


_SKIP_LABELS: dict[SkipReason, str] = {
    SkipReason.SYMLINK: "link simbólico, nunca seguido",
    SkipReason.SPECIAL: "arquivo especial (dispositivo, FIFO ou socket)",
    SkipReason.DEPTH: "pasta além da profundidade máxima",
    SkipReason.FILE_LIMIT: "além do limite de arquivos",
    SkipReason.ENTRY_LIMIT: "além do limite de itens percorridos",
    SkipReason.UNREADABLE_DIRECTORY: "pasta sem permissão de leitura",
}


class FileStatus(StrEnum):
    ANALYZED = "analyzed"
    UNSUPPORTED = "unsupported"
    TOO_LARGE = "too_large"
    UNREADABLE = "unreadable"
    EMPTY = "empty"

    @property
    def label(self) -> str:
        return _STATUS_LABELS[self]

    @property
    def was_read(self) -> bool:
        return self in {FileStatus.ANALYZED, FileStatus.UNSUPPORTED, FileStatus.EMPTY}


_STATUS_LABELS: dict[FileStatus, str] = {
    FileStatus.ANALYZED: "metadados analisados",
    FileStatus.UNSUPPORTED: "formato sem extração de metadados nesta versão",
    FileStatus.TOO_LARGE: "acima do limite de leitura, só tipo e tamanho",
    FileStatus.UNREADABLE: "não foi possível ler",
    FileStatus.EMPTY: "arquivo vazio, sem conteúdo nem metadados",
}


@dataclass(frozen=True, slots=True)
class PlanLimits:
    max_files: int
    max_depth: int
    max_size_bytes: int
    max_total_bytes: int
    max_entries: int
    budget_seconds: float


@dataclass(frozen=True, slots=True)
class PlannedFile:
    path: Path
    display: str
    size: int
    extension: str
    action: PlannedAction


@dataclass(frozen=True, slots=True)
class SkippedEntry:
    display: str
    reason: SkipReason


@dataclass(frozen=True, slots=True)
class ExtractionPlan:
    target: Path
    target_display: str
    kind: TargetKind
    limits: PlanLimits
    files: tuple[PlannedFile, ...] = ()
    skipped: tuple[SkippedEntry, ...] = ()
    skipped_counts: Mapping[SkipReason, int] = field(default_factory=dict)

    @property
    def skipped_total(self) -> int:
        return sum(self.skipped_counts.values())

    @property
    def bytes_to_read(self) -> int:
        return sum(item.size for item in self.files if item.action is PlannedAction.READ)


@dataclass(frozen=True, slots=True)
class FileReport:
    display: str
    size: int
    extension: str
    status: FileStatus
    detected: FileType = FileType.UNKNOWN
    sha256: str | None = None
    fields: tuple[MetadataField, ...] = ()
    positions: tuple[GpsPosition, ...] = ()
    findings: tuple[Finding, ...] = ()
    notes: tuple[str, ...] = ()

    @property
    def has_metadata(self) -> bool:
        return bool(self.fields)

    @property
    def expected_type(self) -> FileType | None:
        return extension_mismatch(self.extension, self.detected)

    def fields_by_category(self) -> tuple[tuple[FieldCategory, tuple[MetadataField, ...]], ...]:
        grouped = {
            category: tuple(item for item in self.fields if item.category is category) for category in FieldCategory
        }
        return tuple((category, items) for category, items in grouped.items() if items)

    def count(self, severity: Severity) -> int:
        return sum(1 for finding in self.findings if finding.severity is severity)


@dataclass(frozen=True, slots=True)
class ExtractionResult:
    plan: ExtractionPlan
    started_at: datetime
    finished_at: datetime
    files: tuple[FileReport, ...] = ()
    interrupted: bool = False
    out_of_time: bool = False
    out_of_bytes: bool = False

    @property
    def read_count(self) -> int:
        return sum(1 for item in self.files if item.status.was_read)

    @property
    def succeeded(self) -> bool:
        return self.read_count > 0

    @property
    def unprocessed(self) -> int:
        return len(self.plan.files) - len(self.files)

    @property
    def duration_seconds(self) -> float:
        return (self.finished_at - self.started_at).total_seconds()

    def count(self, severity: Severity) -> int:
        return sum(item.count(severity) for item in self.files)

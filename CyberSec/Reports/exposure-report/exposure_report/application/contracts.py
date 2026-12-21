from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from exposure_report.domain.extraction import Extraction
from exposure_report.domain.report import ExposureReport, PlannedFile
from exposure_report.domain.sources import SkippedFile


@dataclass(frozen=True, slots=True)
class DirectoryListing:
    files: tuple[PlannedFile, ...]
    skipped: tuple[SkippedFile, ...]
    other_files: int


@dataclass(frozen=True, slots=True)
class FileBytes:
    data: bytes
    size: int


class JsonDirectory(Protocol):
    def check(self, directory: Path) -> None: ...

    def list(self, directory: Path, *, max_files: int, max_depth: int, max_entries: int) -> DirectoryListing: ...

    def read(self, path: Path, *, max_bytes: int) -> FileBytes: ...


class ReportWriter(Protocol):
    def check(self, directory: Path) -> None: ...

    def write(self, directory: Path, stem: str, content: str) -> Path: ...


class ToolReader(Protocol):
    @property
    def tool_id(self) -> str: ...

    @property
    def tool_name(self) -> str: ...

    @property
    def schema_versions(self) -> frozenset[int]: ...

    def read(self, document: Mapping[str, object], source: int) -> Extraction: ...


class ReportRenderer(Protocol):
    def __call__(self, report: ExposureReport) -> str: ...


class Clock(Protocol):
    def now(self) -> datetime: ...

    def monotonic(self) -> float: ...

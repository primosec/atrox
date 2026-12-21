from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from exposure_report.application.contracts import DirectoryListing, FileBytes
from exposure_report.application.service import ExposureReportService
from exposure_report.infrastructure.json_directory import LocalJsonDirectory
from exposure_report.infrastructure.report_file import PrivateReportWriter
from exposure_report.readers.registry import default_readers
from exposure_report.rendering.markdown_report import render_markdown

NOW = datetime(2026, 12, 21, 14, 0, tzinfo=UTC)
TOOL_ROOT = Path(__file__).resolve().parent.parent


class FakeClock:
    def __init__(self, now: datetime = NOW, step: float = 0.0) -> None:
        self._now = now
        self._monotonic = 0.0
        self._step = step

    def now(self) -> datetime:
        return self._now

    def monotonic(self) -> float:
        self._monotonic += self._step
        return self._monotonic

    def advance(self, delta: timedelta) -> None:
        self._now += delta


class InterruptingDirectory(LocalJsonDirectory):
    def __init__(self, after: int) -> None:
        self._after = after
        self.reads = 0

    def read(self, path: Path, *, max_bytes: int) -> FileBytes:
        self.reads += 1
        if self.reads > self._after:
            raise KeyboardInterrupt
        return super().read(path, max_bytes=max_bytes)


class CountingDirectory(LocalJsonDirectory):
    def __init__(self) -> None:
        self.reads = 0
        self.listings = 0

    def list(self, directory: Path, *, max_files: int, max_depth: int, max_entries: int) -> DirectoryListing:
        self.listings += 1
        return super().list(directory, max_files=max_files, max_depth=max_depth, max_entries=max_entries)

    def read(self, path: Path, *, max_bytes: int) -> FileBytes:
        self.reads += 1
        return super().read(path, max_bytes=max_bytes)


def build_service(directory: LocalJsonDirectory | None = None, clock: FakeClock | None = None) -> ExposureReportService:
    return ExposureReportService(
        directory or LocalJsonDirectory(),
        PrivateReportWriter(TOOL_ROOT),
        default_readers(),
        render_markdown,
        clock or FakeClock(),
    )

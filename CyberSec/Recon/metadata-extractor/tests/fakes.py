from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from metadata_extractor.application.contracts import DirectoryEntry, DirectoryListing
from metadata_extractor.application.service import ExtractionService
from metadata_extractor.domain.fields import Extraction
from metadata_extractor.domain.file_types import FileType
from metadata_extractor.infrastructure.formats.reader import FormatMetadataReader
from metadata_extractor.infrastructure.local_filesystem import LocalFileSystem

START = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)


class FakeClock:
    def __init__(self, step: float = 0.0) -> None:
        self.step = step
        self.elapsed = 0.0

    def now(self) -> datetime:
        return START + timedelta(seconds=self.elapsed)

    def monotonic(self) -> float:
        self.elapsed += self.step
        return self.elapsed


class SpyFileSystem:
    def __init__(self) -> None:
        self.real = LocalFileSystem()
        self.reads: list[Path] = []

    def inspect(self, path: Path) -> DirectoryEntry:
        return self.real.inspect(path)

    def list_directory(self, path: Path, limit: int) -> DirectoryListing:
        return self.real.list_directory(path, limit)

    def read(self, path: Path, limit: int) -> bytes:
        self.reads.append(path)
        return self.real.read(path, limit)


class InterruptingReader:
    def __init__(self, after: int, interrupt: type[BaseException] | None = KeyboardInterrupt) -> None:
        self.after = after
        self.calls = 0
        self.interrupt = interrupt
        self.real = FormatMetadataReader()

    def read(self, content: bytes, detected: FileType) -> Extraction:
        self.calls += 1
        if self.calls > self.after and self.interrupt is not None:
            raise self.interrupt
        return self.real.read(content, detected)


def build_service(files: SpyFileSystem | None = None, clock: FakeClock | None = None) -> ExtractionService:
    return ExtractionService(files or SpyFileSystem(), FormatMetadataReader(), clock or FakeClock())

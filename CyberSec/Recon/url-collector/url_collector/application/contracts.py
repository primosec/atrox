from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from url_collector.domain.hosts import DomainScope


@dataclass(frozen=True, slots=True)
class FileContent:
    text: str
    size: int
    truncated: bool = False


@dataclass(frozen=True, slots=True)
class ArchiveBatch:
    lines: tuple[str, ...]
    url: str
    truncated: bool = False


class TextFileReader(Protocol):
    def check(self, path: Path) -> None: ...

    def read(self, path: Path, *, max_bytes: int) -> FileContent: ...


class ArchiveSource(Protocol):
    def query_url(self, scope: DomainScope, *, limit: int) -> str: ...

    def collect(self, scope: DomainScope, *, limit: int, timeout: float) -> ArchiveBatch: ...


class ExportWriter(Protocol):
    def check(self, directory: Path) -> None: ...

    def write(self, directory: Path, stem: str, lines: Sequence[str]) -> Path: ...


class Clock(Protocol):
    def now(self) -> datetime: ...

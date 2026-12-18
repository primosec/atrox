from __future__ import annotations

from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Protocol

from atrox.domain.entities import ScaffoldFile, ScanEvent, ScanOptions
from atrox.domain.ports.system import CancellationToken
from atrox.domain.value_objects import ContentHash, OutputStream


class FileScanner(Protocol):
    def validate_root(self, path: Path) -> Path: ...

    def scan(self, root: Path, options: ScanOptions, cancel: CancellationToken) -> Iterator[ScanEvent]: ...


class PathInspector(Protocol):
    def is_file(self, path: Path) -> bool: ...

    def is_directory(self, path: Path) -> bool: ...


class FileHasher(Protocol):
    def hash_file(self, path: Path, max_bytes: int) -> ContentHash | None: ...


class LogWriter(Protocol):
    @property
    def path(self) -> Path: ...

    def write(self, stream: OutputStream, chunk: str) -> None: ...

    def close(self) -> None: ...


class ExecutionLogStore(Protocol):
    def create(self, name: str) -> LogWriter: ...

    def read_tail(self, path: Path, max_bytes: int) -> str | None: ...


class ResultFileStore(Protocol):
    def prepare(self, name: str) -> Path: ...

    def collect(self, path: Path, max_bytes: int) -> bytes | None: ...


class ReportStore(Protocol):
    def write(self, slug: str, markdown: str) -> Path: ...

    def read(self, path: Path) -> str: ...

    def export(self, path: Path, destination: Path) -> Path: ...


class ExportStore(Protocol):
    def write(self, file_name: str, content: str) -> Path: ...


class ToolScaffoldWriter(Protocol):
    def category_folders(self, root: Path) -> tuple[str, ...]: ...

    def occupied(self, root: Path, folder_name: str) -> tuple[Path, ...]: ...

    def write(self, root: Path, category_folder: str, folder_name: str, files: Sequence[ScaffoldFile]) -> Path: ...

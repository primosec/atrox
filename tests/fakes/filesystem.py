from __future__ import annotations

from collections.abc import Iterator, Sequence
from pathlib import Path

from atrox.domain.entities import ScaffoldFile, ScanEvent, ScanOptions
from atrox.domain.errors import DomainValidationError, EntityNotFoundError
from atrox.domain.ports import CancellationToken
from atrox.domain.value_objects import ContentHash, OutputStream

FAKE_LOGS_DIR = Path("/fake/data/logs/executions")
FAKE_REPORTS_DIR = Path("/fake/data/reports")
FAKE_EXPORTS_DIR = Path("/fake/data/exports")


class FakeFileScanner:
    def __init__(self) -> None:
        self.events: dict[Path, list[ScanEvent]] = {}
        self.rejected_roots: set[Path] = set()
        self.scanned: list[tuple[Path, ScanOptions]] = []

    def script(self, root: Path, *events: ScanEvent) -> None:
        self.events.setdefault(root, []).extend(events)

    def validate_root(self, path: Path) -> Path:
        if not path.is_absolute() or path in self.rejected_roots:
            raise DomainValidationError(f"Diretório inválido: {path}")
        return path

    def scan(self, root: Path, options: ScanOptions, cancel: CancellationToken) -> Iterator[ScanEvent]:
        self.scanned.append((root, options))
        for event in self.events.get(root, []):
            if cancel.cancelled:
                return
            yield event


class FakePathInspector:
    def __init__(self) -> None:
        self.files: set[Path] = set()
        self.directories: set[Path] = set()

    def is_file(self, path: Path) -> bool:
        return path in self.files

    def is_directory(self, path: Path) -> bool:
        return path in self.directories


class FakeFileHasher:
    def __init__(self) -> None:
        self.hashes: dict[Path, ContentHash] = {}
        self.calls: list[tuple[Path, int]] = []

    def set(self, path: Path, content_hash: ContentHash) -> None:
        self.hashes[path] = content_hash

    def hash_file(self, path: Path, max_bytes: int) -> ContentHash | None:
        self.calls.append((path, max_bytes))
        return self.hashes.get(path)


class FakeLogWriter:
    def __init__(self, path: Path) -> None:
        self._path = path
        self.chunks: list[tuple[OutputStream, str]] = []
        self.closed = False

    @property
    def path(self) -> Path:
        return self._path

    def write(self, stream: OutputStream, chunk: str) -> None:
        self.chunks.append((stream, chunk))

    def close(self) -> None:
        self.closed = True


class FakeExecutionLogStore:
    def __init__(self, directory: Path = FAKE_LOGS_DIR) -> None:
        self._directory = directory
        self.writers: list[FakeLogWriter] = []
        self.contents: dict[Path, str] = {}

    def create(self, name: str) -> FakeLogWriter:
        writer = FakeLogWriter(self._directory / f"{name}-{len(self.writers) + 1}.log")
        self.writers.append(writer)
        return writer

    def read_tail(self, path: Path, max_bytes: int) -> str | None:
        content = self.contents.get(path)
        return None if content is None else content[-max_bytes:]


class FakeResultFileStore:
    def __init__(self, directory: Path) -> None:
        self._directory = directory
        self.prepared: list[Path] = []
        self.collected: list[tuple[Path, int]] = []
        self.next_content: bytes | None = b""

    def prepare(self, name: str) -> Path:
        path = self._directory / f"{name}-{len(self.prepared) + 1}.json"
        self.prepared.append(path)
        return path

    def collect(self, path: Path, max_bytes: int) -> bytes | None:
        self.collected.append((path, max_bytes))
        return None if self.next_content is None else self.next_content[:max_bytes]


class FakeToolScaffoldWriter:
    def __init__(self) -> None:
        self.folders: dict[Path, list[str]] = {}
        self.taken: set[Path] = set()
        self.written: dict[Path, tuple[ScaffoldFile, ...]] = {}

    def category_folders(self, root: Path) -> tuple[str, ...]:
        return tuple(sorted(self.folders.get(root, ())))

    def occupied(self, root: Path, folder_name: str) -> tuple[Path, ...]:
        return tuple(sorted(path for path in self.taken if path.parent.parent == root and path.name == folder_name))

    def write(self, root: Path, category_folder: str, folder_name: str, files: Sequence[ScaffoldFile]) -> Path:
        location = root / category_folder / folder_name
        self.written[location] = tuple(files)
        self.taken.add(location)
        return location

    def content(self, location: Path, relative: str) -> str:
        return next(file.content for file in self.written[location] if str(file.path) == relative)


class FakeReportStore:
    def __init__(self, directory: Path = FAKE_REPORTS_DIR) -> None:
        self._directory = directory
        self.documents: dict[Path, str] = {}
        self.exported: list[tuple[Path, Path]] = []

    def write(self, slug: str, markdown: str) -> Path:
        path = self._directory / f"{slug}.md"
        self.documents[path] = markdown
        return path

    def read(self, path: Path) -> str:
        if path not in self.documents:
            raise EntityNotFoundError("Relatório", path)
        return self.documents[path]

    def export(self, path: Path, destination: Path) -> Path:
        exported = destination / path.name
        self.exported.append((path, exported))
        return exported


class FakeExportStore:
    def __init__(self, directory: Path = FAKE_EXPORTS_DIR) -> None:
        self._directory = directory
        self.files: dict[str, str] = {}

    def write(self, file_name: str, content: str) -> Path:
        self.files[file_name] = content
        return self._directory / file_name

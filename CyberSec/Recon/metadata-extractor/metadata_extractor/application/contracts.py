from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from metadata_extractor.domain.fields import Extraction
from metadata_extractor.domain.file_types import FileType


class EntryKind(StrEnum):
    FILE = "file"
    DIRECTORY = "directory"
    SYMLINK = "symlink"
    SPECIAL = "special"
    MISSING = "missing"


@dataclass(frozen=True, slots=True)
class DirectoryEntry:
    path: Path
    name: str
    kind: EntryKind
    size: int = 0


@dataclass(frozen=True, slots=True)
class DirectoryListing:
    entries: tuple[DirectoryEntry, ...]
    truncated: bool = False


class FileSystem(Protocol):
    def inspect(self, path: Path) -> DirectoryEntry: ...

    def list_directory(self, path: Path, limit: int) -> DirectoryListing: ...

    def read(self, path: Path, limit: int) -> bytes: ...


class MetadataReader(Protocol):
    def read(self, content: bytes, detected: FileType) -> Extraction: ...


class Clock(Protocol):
    def now(self) -> datetime: ...

    def monotonic(self) -> float: ...

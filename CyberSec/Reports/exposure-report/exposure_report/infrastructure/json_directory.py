from __future__ import annotations

import os
import stat
from dataclasses import dataclass, field
from pathlib import Path

from exposure_report.application.contracts import DirectoryListing, FileBytes
from exposure_report.domain.errors import FileReadError, InputDirectoryError
from exposure_report.domain.report import PlannedFile
from exposure_report.domain.sources import SkippedFile, SkipReason
from exposure_report.domain.text import printable

JSON_SUFFIX = ".json"
MAX_SHOWN_PATH = 300
NO_FOLLOW = getattr(os, "O_NOFOLLOW", 0)
NON_BLOCKING = getattr(os, "O_NONBLOCK", 0)
BINARY = getattr(os, "O_BINARY", 0)


@dataclass(slots=True)
class _Walk:
    root: Path
    max_files: int
    max_depth: int
    max_entries: int
    files: list[PlannedFile] = field(default_factory=list)
    skipped: list[SkippedFile] = field(default_factory=list)
    other_files: int = 0
    entries: int = 0
    stopped: bool = False

    def skip(self, path: Path, reason: SkipReason) -> None:
        self.skipped.append(SkippedFile(display_of(self.root, path), reason))


class LocalJsonDirectory:
    def check(self, directory: Path) -> None:
        shown = printable(str(directory), MAX_SHOWN_PATH)
        try:
            mode = directory.lstat().st_mode
        except OSError as error:
            raise InputDirectoryError(f"Pasta de entrada inacessível: {shown}: {error.strerror or error}") from None
        if stat.S_ISLNK(mode):
            raise InputDirectoryError(f"A pasta de entrada é um link simbólico e não é seguida: {shown}")
        if not stat.S_ISDIR(mode):
            raise InputDirectoryError(f"A entrada precisa ser uma pasta existente: {shown}")

    def list(self, directory: Path, *, max_files: int, max_depth: int, max_entries: int) -> DirectoryListing:
        self.check(directory)
        walk = _Walk(directory, max_files, max_depth, max_entries)
        _visit(walk, directory, 0)
        return DirectoryListing(tuple(walk.files), tuple(walk.skipped), walk.other_files)

    def read(self, path: Path, *, max_bytes: int) -> FileBytes:
        shown = printable(str(path), MAX_SHOWN_PATH)
        try:
            descriptor = os.open(path, os.O_RDONLY | NO_FOLLOW | NON_BLOCKING | BINARY)
        except OSError as error:
            raise FileReadError(f"não foi possível abrir {shown}: {error.strerror or error}") from None
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise FileReadError(f"não é arquivo comum: {shown}")
            try:
                data = stream.read(max_bytes + 1)
            except OSError as error:
                raise FileReadError(f"falha ao ler {shown}: {error.strerror or error}") from None
        return FileBytes(data, info.st_size)


def display_of(root: Path, path: Path) -> str:
    try:
        relative = path.relative_to(root)
    except ValueError:
        relative = path
    return printable(relative.as_posix() or ".", MAX_SHOWN_PATH)


def _visit(walk: _Walk, directory: Path, depth: int) -> None:
    try:
        with os.scandir(directory) as iterator:
            entries = sorted(iterator, key=lambda entry: entry.name)
    except OSError:
        walk.skip(directory, SkipReason.UNREADABLE)
        return
    subdirectories: list[Path] = []
    for entry in entries:
        if walk.stopped:
            return
        walk.entries += 1
        if walk.entries > walk.max_entries:
            walk.stopped = True
            walk.skip(Path(entry.path), SkipReason.ENTRY_LIMIT)
            return
        _classify(walk, entry, depth, subdirectories)
    for subdirectory in subdirectories:
        _visit(walk, subdirectory, depth + 1)


def _classify(walk: _Walk, entry: os.DirEntry[str], depth: int, subdirectories: list[Path]) -> None:
    path = Path(entry.path)
    try:
        info = entry.stat(follow_symlinks=False)
    except OSError:
        walk.skip(path, SkipReason.UNREADABLE)
        return
    mode = info.st_mode
    is_json = entry.name.lower().endswith(JSON_SUFFIX)
    if stat.S_ISLNK(mode):
        walk.skip(path, SkipReason.SYMLINK)
    elif stat.S_ISDIR(mode):
        if depth < walk.max_depth:
            subdirectories.append(path)
        else:
            walk.skip(path, SkipReason.DEPTH)
    elif not is_json:
        walk.other_files += 1
    elif not stat.S_ISREG(mode):
        walk.skip(path, SkipReason.SPECIAL)
    elif len(walk.files) >= walk.max_files:
        walk.skip(path, SkipReason.FILE_LIMIT)
    else:
        walk.files.append(PlannedFile(path, display_of(walk.root, path), info.st_size))

from __future__ import annotations

import contextlib
import os
import stat
from pathlib import Path
from typing import BinaryIO

from metadata_extractor.application.contracts import DirectoryEntry, DirectoryListing, EntryKind

READ_CHUNK = 1_024 * 1_024
_BASE_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_NOFOLLOW", 0)
    | getattr(os, "O_NONBLOCK", 0)
    | getattr(os, "O_CLOEXEC", 0)
    | getattr(os, "O_BINARY", 0)
)
_NO_ACCESS_TIME = getattr(os, "O_NOATIME", 0)


class LocalFileSystem:
    def inspect(self, path: Path) -> DirectoryEntry:
        try:
            status = path.lstat()
        except (OSError, ValueError):
            return DirectoryEntry(path, path.name, EntryKind.MISSING)
        return DirectoryEntry(path, path.name, _kind_of(status.st_mode), status.st_size)

    def list_directory(self, path: Path, limit: int) -> DirectoryListing:
        entries: list[DirectoryEntry] = []
        with os.scandir(path) as iterator:
            for item in iterator:
                if len(entries) >= limit:
                    return DirectoryListing(tuple(entries), truncated=True)
                entries.append(self._entry(path, item))
        return DirectoryListing(tuple(entries))

    def read(self, path: Path, limit: int) -> bytes:
        descriptor = _open_without_following(path)
        with os.fdopen(descriptor, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise OSError(0, "não é um arquivo comum")
            return _read_up_to(stream, limit + 1)

    @staticmethod
    def _entry(directory: Path, item: os.DirEntry[str]) -> DirectoryEntry:
        path = directory / item.name
        try:
            status = item.stat(follow_symlinks=False)
        except OSError:
            return DirectoryEntry(path, item.name, EntryKind.MISSING)
        return DirectoryEntry(path, item.name, _kind_of(status.st_mode), status.st_size)


def _kind_of(mode: int) -> EntryKind:
    if stat.S_ISLNK(mode):
        return EntryKind.SYMLINK
    if stat.S_ISREG(mode):
        return EntryKind.FILE
    if stat.S_ISDIR(mode):
        return EntryKind.DIRECTORY
    return EntryKind.SPECIAL


def _open_without_following(path: Path) -> int:
    if _NO_ACCESS_TIME:
        with contextlib.suppress(PermissionError):
            return os.open(path, _BASE_FLAGS | _NO_ACCESS_TIME)
    return os.open(path, _BASE_FLAGS)


def _read_up_to(stream: BinaryIO, limit: int) -> bytes:
    chunks: list[bytes] = []
    remaining = limit
    while remaining > 0:
        chunk = stream.read(min(READ_CHUNK, remaining))
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)

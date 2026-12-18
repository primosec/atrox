from __future__ import annotations

import contextlib
import os
import stat
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from atrox.infrastructure.platform.files import PRIVATE_FILE_MODE, restrict_file

READ_CHUNK_SIZE = 1_024 * 1_024
_READ_FLAGS = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
_EXCLUSIVE_WRITE_FLAGS = (
    os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
)


class NotRegularFileError(OSError):
    pass


@dataclass(frozen=True, slots=True)
class OpenedRegularFile:
    descriptor: int
    size: int

    def chunks(self, chunk_size: int = READ_CHUNK_SIZE) -> Iterator[bytes]:
        while chunk := os.read(self.descriptor, chunk_size):
            yield chunk

    def read_at_most(self, limit: int) -> bytes:
        collected = bytearray()
        while len(collected) < limit:
            chunk = os.read(self.descriptor, min(READ_CHUNK_SIZE, limit - len(collected)))
            if not chunk:
                break
            collected.extend(chunk)
        return bytes(collected)


@contextlib.contextmanager
def open_regular_file(path: Path) -> Iterator[OpenedRegularFile]:
    expected = os.lstat(path)
    if not stat.S_ISREG(expected.st_mode):
        raise NotRegularFileError(f"Não é um arquivo regular: {path}")
    descriptor = os.open(path, _READ_FLAGS)
    try:
        opened = os.fstat(descriptor)
        if not _is_same_regular_file(expected, opened):
            raise NotRegularFileError(f"Arquivo alterado durante a abertura: {path}")
        yield OpenedRegularFile(descriptor, opened.st_size)
    finally:
        os.close(descriptor)


def read_regular_file(path: Path, max_bytes: int) -> bytes | None:
    with open_regular_file(path) as opened:
        if opened.size > max_bytes:
            return None
        content = opened.read_at_most(max_bytes + 1)
    return content if len(content) <= max_bytes else None


def write_new_private_file(path: Path, data: bytes) -> None:
    write_new_file(path, data, PRIVATE_FILE_MODE)
    restrict_file(path)


def write_new_file(path: Path, data: bytes, mode: int) -> None:
    descriptor = os.open(path, _EXCLUSIVE_WRITE_FLAGS, mode)
    try:
        _write_all(descriptor, data)
        os.fsync(descriptor)
    except BaseException:
        os.close(descriptor)
        with contextlib.suppress(OSError):
            path.unlink()
        raise
    os.close(descriptor)


def _write_all(descriptor: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        written = os.write(descriptor, view)
        view = view[written:]


def _is_same_regular_file(expected: os.stat_result, opened: os.stat_result) -> bool:
    return stat.S_ISREG(opened.st_mode) and expected.st_ino == opened.st_ino and expected.st_dev == opened.st_dev

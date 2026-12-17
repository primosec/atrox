from __future__ import annotations

import os
import re
import threading
from collections.abc import Iterator
from datetime import UTC
from pathlib import Path
from typing import TextIO

from atrox.domain.ports import Clock
from atrox.domain.value_objects import OutputStream
from atrox.infrastructure.platform.files import create_private_file, ensure_private_directory

MAX_NAME_LENGTH = 80
MAX_NAME_ATTEMPTS = 100
DEFAULT_LOG_NAME = "execution"
_UNSAFE_NAME_CHARACTERS = re.compile(r"[^A-Za-z0-9._-]+")
_LINE_FRAGMENTS = re.compile(r"[^\n]*\n|[^\n]+")
_APPEND_FLAGS = os.O_WRONLY | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)


class FileLogWriter:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        self._handle: TextIO | None = os.fdopen(os.open(path, _APPEND_FLAGS), "a", encoding="utf-8", newline="")
        self._open_line_stream: OutputStream | None = None

    @property
    def path(self) -> Path:
        return self._path

    def write(self, stream: OutputStream, chunk: str) -> None:
        with self._lock:
            if self._handle is None:
                return
            for line in _LINE_FRAGMENTS.findall(chunk):
                self._write_line_fragment(self._handle, stream, line)
            self._handle.flush()

    def close(self) -> None:
        with self._lock:
            if self._handle is None:
                return
            if self._open_line_stream is not None:
                self._handle.write("\n")
            self._handle.close()
            self._handle = None

    def _write_line_fragment(self, handle: TextIO, stream: OutputStream, fragment: str) -> None:
        if self._open_line_stream is not None and self._open_line_stream is not stream:
            handle.write("\n")
            self._open_line_stream = None
        if self._open_line_stream is None:
            handle.write(f"[{stream.value}] ")
        handle.write(fragment)
        self._open_line_stream = None if fragment.endswith("\n") else stream


class FileExecutionLogStore:
    def __init__(self, directory: Path, clock: Clock) -> None:
        self._directory = directory
        self._clock = clock

    def create(self, name: str) -> FileLogWriter:
        directory = ensure_private_directory(self._directory).resolve()
        timestamp = self._clock.now().astimezone(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        for file_name in _candidate_names(f"{timestamp}-{sanitize_log_name(name)}"):
            try:
                path = create_private_file(directory / file_name)
            except FileExistsError:
                continue
            return FileLogWriter(path)
        raise FileExistsError(f"Não foi possível criar um arquivo de log exclusivo para {name}")


def sanitize_log_name(name: str) -> str:
    sanitized = _UNSAFE_NAME_CHARACTERS.sub("-", name).strip(".-")[:MAX_NAME_LENGTH]
    return sanitized or DEFAULT_LOG_NAME


def _candidate_names(stem: str) -> Iterator[str]:
    yield f"{stem}.log"
    for index in range(2, MAX_NAME_ATTEMPTS + 1):
        yield f"{stem}-{index}.log"

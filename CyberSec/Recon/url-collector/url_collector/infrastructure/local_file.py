from __future__ import annotations

import os
import stat
from pathlib import Path

from url_collector.application.contracts import FileContent
from url_collector.domain.errors import InputFileError
from url_collector.domain.text import printable

MAX_SHOWN_PATH = 200
NO_FOLLOW = getattr(os, "O_NOFOLLOW", 0)
NON_BLOCKING = getattr(os, "O_NONBLOCK", 0)
BINARY = getattr(os, "O_BINARY", 0)
NEWLINE = b"\n"


class LocalTextFileReader:
    def check(self, path: Path) -> None:
        shown = printable(str(path), MAX_SHOWN_PATH)
        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            raise InputFileError(f"Arquivo de entrada não encontrado: {shown}") from None
        except OSError as error:
            raise InputFileError(f"Não foi possível acessar {shown}: {error.strerror or error}") from None
        if stat.S_ISLNK(mode):
            raise InputFileError(f"O arquivo de entrada é um link simbólico e não é seguido: {shown}")
        if not stat.S_ISREG(mode):
            raise InputFileError(f"A entrada precisa ser um arquivo comum: {shown}")

    def read(self, path: Path, *, max_bytes: int) -> FileContent:
        self.check(path)
        shown = printable(str(path), MAX_SHOWN_PATH)
        try:
            descriptor = os.open(path, os.O_RDONLY | NO_FOLLOW | NON_BLOCKING | BINARY)
        except OSError as error:
            raise InputFileError(f"Não foi possível abrir {shown}: {error.strerror or error}") from None
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise InputFileError(f"A entrada precisa ser um arquivo comum: {shown}")
            data = stream.read(max_bytes + 1)
        truncated = len(data) > max_bytes
        if truncated:
            data = data[:max_bytes]
            data = data[: data.rfind(NEWLINE) + 1] if NEWLINE in data else b""
        return FileContent(data.decode("utf-8", errors="replace"), info.st_size, truncated)

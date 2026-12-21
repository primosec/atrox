from __future__ import annotations

import os
import stat
from pathlib import Path

from exposure_report.domain.errors import OutputDirectoryError, ReportWriteError
from exposure_report.domain.text import printable

REPORT_MODE = 0o600
MAX_SHOWN_PATH = 300
MAX_NAME_ATTEMPTS = 20
NO_FOLLOW = getattr(os, "O_NOFOLLOW", 0)
BINARY = getattr(os, "O_BINARY", 0)
SUFFIX = ".md"


class PrivateReportWriter:
    def __init__(self, protected_root: Path) -> None:
        self._protected_root = protected_root.resolve()

    def check(self, directory: Path) -> None:
        shown = printable(str(directory), MAX_SHOWN_PATH)
        try:
            mode = directory.lstat().st_mode
        except OSError as error:
            raise OutputDirectoryError(f"Pasta de saída inacessível: {shown}: {error.strerror or error}") from None
        if stat.S_ISLNK(mode):
            raise OutputDirectoryError(f"A pasta de saída é um link simbólico e não é seguida: {shown}")
        if not stat.S_ISDIR(mode):
            raise OutputDirectoryError(f"A saída precisa de uma pasta existente: {shown}")
        if directory.resolve().is_relative_to(self._protected_root):
            raise OutputDirectoryError(
                "A pasta da ferramenta não recebe relatórios gerados; escolha outra pasta de saída"
            )

    def write(self, directory: Path, stem: str, content: str) -> Path:
        try:
            self.check(directory)
        except OutputDirectoryError as error:
            raise ReportWriteError(str(error)) from None
        data = content.encode("utf-8")
        for attempt in range(1, MAX_NAME_ATTEMPTS + 1):
            path = directory / (f"{stem}{SUFFIX}" if attempt == 1 else f"{stem}-{attempt}{SUFFIX}")
            try:
                descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | NO_FOLLOW | BINARY, REPORT_MODE)
            except FileExistsError:
                continue
            except OSError as error:
                raise ReportWriteError(f"Não foi possível criar o relatório: {error.strerror or error}") from None
            return _write_all(descriptor, path, data)
        raise ReportWriteError("Já existem relatórios com esse nome; tente de novo em alguns segundos")


def _write_all(descriptor: int, path: Path, data: bytes) -> Path:
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
    except OSError as error:
        raise ReportWriteError(
            f"Falha ao gravar {printable(str(path), MAX_SHOWN_PATH)}: {error.strerror or error}"
        ) from None
    return path

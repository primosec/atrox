from __future__ import annotations

import os
import stat
from collections.abc import Sequence
from pathlib import Path

from url_collector.domain.errors import ExportError
from url_collector.domain.text import printable

EXPORT_MODE = 0o600
MAX_SHOWN_PATH = 200
MAX_NAME_ATTEMPTS = 20
NO_FOLLOW = getattr(os, "O_NOFOLLOW", 0)
BINARY = getattr(os, "O_BINARY", 0)
SUFFIX = ".txt"


class PrivateExportWriter:
    def __init__(self, protected_root: Path) -> None:
        self._protected_root = protected_root.resolve()

    def check(self, directory: Path) -> None:
        shown = printable(str(directory), MAX_SHOWN_PATH)
        try:
            mode = directory.lstat().st_mode
        except OSError as error:
            raise ExportError(f"Pasta de exportação inacessível: {shown}: {error.strerror or error}") from None
        if stat.S_ISLNK(mode):
            raise ExportError(f"A pasta de exportação é um link simbólico e não é seguida: {shown}")
        if not stat.S_ISDIR(mode):
            raise ExportError(f"A exportação precisa de uma pasta existente: {shown}")
        if directory.resolve().is_relative_to(self._protected_root):
            raise ExportError("A pasta da ferramenta não recebe arquivos gerados; escolha outra pasta de exportação")

    def write(self, directory: Path, stem: str, lines: Sequence[str]) -> Path:
        self.check(directory)
        content = "".join(f"{line}\n" for line in lines).encode("utf-8")
        for attempt in range(1, MAX_NAME_ATTEMPTS + 1):
            path = directory / (f"{stem}{SUFFIX}" if attempt == 1 else f"{stem}-{attempt}{SUFFIX}")
            try:
                descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | NO_FOLLOW | BINARY, EXPORT_MODE)
            except FileExistsError:
                continue
            except OSError as error:
                raise ExportError(
                    f"Não foi possível criar o arquivo de exportação: {error.strerror or error}"
                ) from None
            return _write_all(descriptor, path, content)
        raise ExportError("Já existem arquivos de exportação com esse nome; tente de novo em alguns segundos")


def _write_all(descriptor: int, path: Path, content: bytes) -> Path:
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
    except OSError as error:
        raise ExportError(
            f"Falha ao gravar {printable(str(path), MAX_SHOWN_PATH)}: {error.strerror or error}"
        ) from None
    return path

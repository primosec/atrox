from __future__ import annotations

import re
from pathlib import Path

from atrox.domain.errors import DomainValidationError
from atrox.infrastructure.filesystem.safe_file import write_new_private_file
from atrox.infrastructure.platform.files import ensure_private_directory

_FILE_NAME_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,199}")


class FileExportStore:
    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def write(self, file_name: str, content: str) -> Path:
        _validate_file_name(file_name)
        target = ensure_private_directory(self._directory).resolve() / file_name
        try:
            write_new_private_file(target, content.encode("utf-8"))
        except FileExistsError as error:
            raise DomainValidationError(f"O arquivo de exportação já existe: {target}") from error
        return target


def _validate_file_name(file_name: str) -> None:
    if not _FILE_NAME_PATTERN.fullmatch(file_name) or ".." in file_name:
        raise DomainValidationError(f"Nome de arquivo de exportação inválido: {file_name!r}")

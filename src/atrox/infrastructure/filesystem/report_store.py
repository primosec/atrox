from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

from atrox.domain.errors import DomainValidationError
from atrox.domain.services import ensure_within
from atrox.infrastructure.filesystem.safe_file import read_regular_file, write_new_private_file
from atrox.infrastructure.platform.files import ensure_private_directory

MAX_REPORT_BYTES = 16 * 1_024 * 1_024
MAX_NAME_ATTEMPTS = 1_000
REPORT_SUFFIX = ".md"
_SLUG_PATTERN = re.compile(r"[a-z0-9][a-z0-9-]{0,159}")


class MarkdownReportStore:
    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def write(self, slug: str, markdown: str) -> Path:
        if not _SLUG_PATTERN.fullmatch(slug):
            raise DomainValidationError(f"Identificador de relatório inválido: {slug!r}")
        content = markdown.encode("utf-8")
        if len(content) > MAX_REPORT_BYTES:
            raise DomainValidationError("O relatório excede o tamanho máximo permitido de 16 MiB")
        directory = ensure_private_directory(self._directory).resolve()
        for file_name in _candidate_names(slug):
            target = directory / file_name
            try:
                write_new_private_file(target, content)
            except FileExistsError:
                continue
            return target
        raise DomainValidationError(f"Não foi possível gerar um nome único para o relatório: {slug}")

    def read(self, path: Path) -> str:
        return self._read_bytes(path).decode("utf-8", errors="replace")

    def export(self, path: Path, destination: Path) -> Path:
        content = self._read_bytes(path)
        target = _export_target(path, destination.expanduser())
        try:
            write_new_private_file(target, content)
        except FileExistsError as error:
            raise DomainValidationError(f"O arquivo de destino já existe: {target}") from error
        except OSError as error:
            raise DomainValidationError(f"Não foi possível exportar o relatório: {error.strerror or error}") from error
        return target

    def _read_bytes(self, path: Path) -> bytes:
        resolved = ensure_within(path, self._directory)
        try:
            content = read_regular_file(resolved, MAX_REPORT_BYTES)
        except OSError as error:
            raise DomainValidationError(f"Não foi possível ler o relatório: {path}") from error
        if content is None:
            raise DomainValidationError("O relatório excede o tamanho máximo permitido de 16 MiB")
        return content


def _candidate_names(slug: str) -> Iterator[str]:
    yield f"{slug}{REPORT_SUFFIX}"
    for index in range(2, MAX_NAME_ATTEMPTS + 1):
        yield f"{slug}-{index}{REPORT_SUFFIX}"


def _export_target(source: Path, destination: Path) -> Path:
    target = destination / source.name if destination.is_dir() else destination
    parent = target.parent.resolve()
    if not parent.is_dir():
        raise DomainValidationError(f"O diretório de destino não existe: {parent}")
    resolved_target = parent / target.name
    if resolved_target.exists() or resolved_target.is_symlink():
        raise DomainValidationError(f"O arquivo de destino já existe: {resolved_target}")
    return resolved_target

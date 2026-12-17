from __future__ import annotations

import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from installer.errors import CorruptedStateError
from installer.models import DistributionFormat, InterfaceMode, OsFamily
from installer.toml_writer import TomlValue, render_toml

STATE_SCHEMA_VERSION = 1
PRIVATE_DIRECTORY_MODE = 0o700
PRIVATE_FILE_MODE = 0o600
RECONFIGURE_HINT = "Execute novamente com --reconfigure para refazer a configuração."


@dataclass(frozen=True, slots=True)
class InstallState:
    mode: InterfaceMode
    distribution: DistributionFormat
    os_family: OsFamily
    created_at: datetime
    python: str
    venv: str
    binary: str = ""
    shortcut: str = ""
    version: int = STATE_SCHEMA_VERSION

    def to_table(self) -> dict[str, TomlValue]:
        return {
            "version": self.version,
            "mode": self.mode.value,
            "format": self.distribution.value,
            "os": self.os_family.value,
            "created_at": self.created_at.isoformat(timespec="seconds"),
            "python": self.python,
            "venv": self.venv,
            "binary": self.binary,
            "shortcut": self.shortcut,
        }

    @classmethod
    def from_table(cls, table: Mapping[str, object]) -> InstallState:
        version = table.get("version")
        if version != STATE_SCHEMA_VERSION:
            raise CorruptedStateError(f"Versão do arquivo de instalação não suportada: {version!r}", RECONFIGURE_HINT)
        try:
            return cls(
                mode=InterfaceMode(_text(table, "mode")),
                distribution=DistributionFormat(_text(table, "format")),
                os_family=OsFamily(_text(table, "os")),
                created_at=_timestamp(_text(table, "created_at")),
                python=_text(table, "python"),
                venv=_text(table, "venv"),
                binary=_text(table, "binary", required=False),
                shortcut=_text(table, "shortcut", required=False),
            )
        except ValueError as error:
            raise CorruptedStateError(f"Arquivo de instalação inválido: {error}", RECONFIGURE_HINT) from error


class InstallStateStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> InstallState | None:
        if not self._path.exists():
            return None
        try:
            table = tomllib.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
            raise CorruptedStateError(
                f"Não foi possível ler {self._path}: {error}",
                RECONFIGURE_HINT,
            ) from error
        return InstallState.from_table(table)

    def save(self, state: InstallState) -> None:
        directory = self._path.parent
        directory.mkdir(mode=PRIVATE_DIRECTORY_MODE, parents=True, exist_ok=True)
        _restrict_permissions(directory, PRIVATE_DIRECTORY_MODE)
        temporary = self._path.with_name(f".{self._path.name}.tmp")
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, PRIVATE_FILE_MODE)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(render_toml(state.to_table()))
            handle.flush()
            os.fsync(handle.fileno())
        _restrict_permissions(temporary, PRIVATE_FILE_MODE)
        temporary.replace(self._path)


def _text(table: Mapping[str, object], key: str, *, required: bool = True) -> str:
    value = table.get(key, None if required else "")
    if not isinstance(value, str):
        raise ValueError(f"campo '{key}' ausente ou com tipo incorreto")
    return value


def _timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("campo 'created_at' sem fuso horário")
    return parsed


def _restrict_permissions(path: Path, mode: int) -> None:
    if os.name == "posix":
        path.chmod(mode)

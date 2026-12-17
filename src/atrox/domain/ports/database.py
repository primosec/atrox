from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from atrox.domain.ports.repositories import UnitOfWork
from atrox.domain.value_objects import DatabaseEncryption


@dataclass(frozen=True, slots=True)
class DatabaseInfo:
    path: Path
    encryption: DatabaseEncryption
    size_bytes: int
    schema_version: int


class Database(Protocol):
    def unit_of_work(self) -> UnitOfWork: ...

    def info(self) -> DatabaseInfo: ...

    def integrity_ok(self) -> bool: ...

    def rekey(self, new_key: bytearray | None) -> None: ...

    def backup_to(self, destination: Path) -> None: ...

    def verify_backup(self, source: Path) -> bool: ...

    def restore_from(self, source: Path) -> None: ...

    def close(self) -> None: ...


class DatabaseGateway(Protocol):
    @property
    def encryption_available(self) -> bool: ...

    @property
    def path(self) -> Path: ...

    def exists(self) -> bool: ...

    def create(self, key: bytearray | None) -> Database: ...

    def open(self, key: bytearray | None) -> Database: ...

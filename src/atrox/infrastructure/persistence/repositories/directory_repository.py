from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from atrox.domain.entities import WatchedDirectory
from atrox.domain.errors import DomainValidationError, EntityNotFoundError
from atrox.infrastructure.persistence.columns import (
    decode_bool,
    decode_optional_datetime,
    encode_bool,
    encode_optional_datetime,
)
from atrox.infrastructure.persistence.connection import Connection
from atrox.infrastructure.persistence.sql import Row, SqlExecutor

ENTITY_NAME = "Diretório monitorado"


class SqliteWatchedDirectoryRepository:
    def __init__(self, connection: Connection) -> None:
        self._sql = SqlExecutor(connection, ENTITY_NAME)

    def get(self, directory_id: int) -> WatchedDirectory | None:
        row = self._sql.fetch_one("SELECT * FROM watched_directories WHERE id = ?", (directory_id,))
        return None if row is None else _directory_from_row(row)

    def get_by_path(self, path: Path) -> WatchedDirectory | None:
        row = self._sql.fetch_one("SELECT * FROM watched_directories WHERE path = ?", (str(path),))
        return None if row is None else _directory_from_row(row)

    def list(self) -> Sequence[WatchedDirectory]:
        rows = self._sql.fetch_all("SELECT * FROM watched_directories ORDER BY path, id")
        return [_directory_from_row(row) for row in rows]

    def add(self, directory: WatchedDirectory) -> WatchedDirectory:
        if directory.id is not None:
            raise DomainValidationError("Diretório novo não pode ter identificador definido")
        directory_id = self._sql.insert(
            "INSERT INTO watched_directories (path, enabled, added_at) VALUES (?, ?, ?)",
            (str(directory.path), encode_bool(directory.enabled), encode_optional_datetime(directory.added_at)),
            identifier=directory.path,
        )
        return replace(directory, id=directory_id)

    def delete(self, directory_id: int) -> None:
        if self._sql.execute("DELETE FROM watched_directories WHERE id = ?", (directory_id,)) == 0:
            raise EntityNotFoundError(ENTITY_NAME, directory_id)


def _directory_from_row(row: Row) -> WatchedDirectory:
    return WatchedDirectory(
        id=int(row["id"]),
        path=Path(row["path"]),
        enabled=decode_bool(row["enabled"]),
        added_at=decode_optional_datetime(row["added_at"]),
    )

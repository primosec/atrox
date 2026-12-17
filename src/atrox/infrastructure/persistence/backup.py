from __future__ import annotations

from contextlib import closing
from pathlib import Path

from atrox.domain.errors import AtroxError, BackupError
from atrox.infrastructure.persistence.connection import DRIVER_ERRORS, Connection, open_connection
from atrox.infrastructure.persistence.database_files import remove_database_files
from atrox.infrastructure.persistence.integrity import has_catalog_schema, passes_integrity_checks
from atrox.infrastructure.persistence.migrations.migrator import LATEST_SCHEMA_VERSION, schema_version
from atrox.infrastructure.platform.files import create_private_file, restrict_file

RECOVERABLE_ERRORS: tuple[type[Exception], ...] = (AtroxError, OSError, *DRIVER_ERRORS)


def write_backup(source: Connection, destination: Path, key: bytearray | None) -> None:
    _reserve_destination(destination)
    try:
        source.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        with closing(open_connection(destination, key)) as target:
            source.backup(target)
            target.execute("PRAGMA journal_mode = DELETE")
        restrict_file(destination)
    except RECOVERABLE_ERRORS as error:
        remove_database_files(destination)
        raise BackupError(f"Falha ao criar o backup do banco de dados: {destination.name}") from error


def _reserve_destination(destination: Path) -> None:
    try:
        create_private_file(destination)
    except FileExistsError as error:
        raise BackupError(f"O arquivo de destino do backup já existe: {destination.name}") from error
    except OSError as error:
        raise BackupError(f"Não foi possível criar o arquivo de backup: {destination.name}") from error


def is_valid_backup(source: Path, key: bytearray | None) -> bool:
    if not source.is_file():
        return False
    try:
        with closing(open_connection(source, key, read_only=True)) as connection:
            return _is_usable_catalog(connection, encrypted=key is not None)
    except RECOVERABLE_ERRORS:
        return False


def _is_usable_catalog(connection: Connection, *, encrypted: bool) -> bool:
    return (
        passes_integrity_checks(connection, encrypted)
        and schema_version(connection) <= LATEST_SCHEMA_VERSION
        and has_catalog_schema(connection)
    )

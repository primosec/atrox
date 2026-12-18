from __future__ import annotations

from dataclasses import dataclass

from atrox.domain.errors import DatabaseError
from atrox.infrastructure.persistence.connection import DRIVER_ERRORS, Connection, query_scalar
from atrox.infrastructure.persistence.migrations import (
    m0001_initial,
    m0002_tool_manifest,
    m0003_tool_parameters,
    m0004_profile_approval,
    m0005_structured_output,
)


@dataclass(frozen=True, slots=True)
class Migration:
    version: int
    statements: tuple[str, ...]


MIGRATIONS: tuple[Migration, ...] = (
    Migration(m0001_initial.VERSION, m0001_initial.STATEMENTS),
    Migration(m0002_tool_manifest.VERSION, m0002_tool_manifest.STATEMENTS),
    Migration(m0003_tool_parameters.VERSION, m0003_tool_parameters.STATEMENTS),
    Migration(m0004_profile_approval.VERSION, m0004_profile_approval.STATEMENTS),
    Migration(m0005_structured_output.VERSION, m0005_structured_output.STATEMENTS),
)
LATEST_SCHEMA_VERSION = max(migration.version for migration in MIGRATIONS)


class NewerSchemaError(DatabaseError):
    def __init__(self, found: int) -> None:
        super().__init__(
            f"O banco usa o esquema versão {found}, mais novo que o suportado ({LATEST_SCHEMA_VERSION}). "
            "Atualize o ATROX antes de abrir este banco."
        )
        self.found = found


def schema_version(connection: Connection) -> int:
    return int(query_scalar(connection, "PRAGMA user_version"))


def ensure_supported_schema(connection: Connection) -> int:
    current = schema_version(connection)
    if current > LATEST_SCHEMA_VERSION:
        raise NewerSchemaError(current)
    return current


def apply_migrations(connection: Connection) -> int:
    current = ensure_supported_schema(connection)
    for migration in pending_migrations(current):
        _apply(connection, migration)
    return schema_version(connection)


def pending_migrations(current_version: int) -> tuple[Migration, ...]:
    return tuple(
        migration
        for migration in sorted(MIGRATIONS, key=lambda candidate: candidate.version)
        if migration.version > current_version
    )


def _apply(connection: Connection, migration: Migration) -> None:
    try:
        connection.execute("BEGIN IMMEDIATE")
        if schema_version(connection) < migration.version:
            for statement in migration.statements:
                connection.execute(statement)
            connection.execute(f"PRAGMA user_version = {int(migration.version)}")
        connection.execute("COMMIT")
    except DRIVER_ERRORS as error:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise DatabaseError(f"Falha ao aplicar a migração de esquema {migration.version}") from error

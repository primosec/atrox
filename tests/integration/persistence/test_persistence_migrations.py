from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from atrox.domain.errors import DatabaseError
from atrox.infrastructure.persistence.connection import open_connection
from atrox.infrastructure.persistence.gateway import SqliteDatabaseGateway
from atrox.infrastructure.persistence.migrations.migrator import (
    LATEST_SCHEMA_VERSION,
    MIGRATIONS,
    NewerSchemaError,
    apply_migrations,
    pending_migrations,
    schema_version,
)

pytestmark = pytest.mark.integration

EXPECTED_TABLES = {
    "app_settings",
    "audit_events",
    "execution_history",
    "execution_profiles",
    "lab_environments",
    "report_index",
    "tool_categories",
    "tool_tag_map",
    "tool_tags",
    "tools",
    "watched_directories",
}


def table_names(path: Path) -> set[str]:
    with closing(open_connection(path, None)) as connection:
        rows = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {str(row["name"]) for row in rows}


def test_migrations_are_strictly_increasing() -> None:
    versions = [migration.version for migration in MIGRATIONS]

    assert versions == sorted(set(versions))
    assert versions[0] == 1
    assert versions[-1] == LATEST_SCHEMA_VERSION


def test_pending_migrations_skip_applied_versions() -> None:
    assert pending_migrations(0) == MIGRATIONS
    assert pending_migrations(LATEST_SCHEMA_VERSION) == ()


def test_create_applies_full_schema(database_path: Path) -> None:
    SqliteDatabaseGateway(database_path).create(None).close()

    assert table_names(database_path) >= EXPECTED_TABLES


def test_migrations_are_idempotent(database_path: Path) -> None:
    SqliteDatabaseGateway(database_path).create(None).close()

    with closing(open_connection(database_path, None)) as connection:
        assert apply_migrations(connection) == LATEST_SCHEMA_VERSION
        assert apply_migrations(connection) == LATEST_SCHEMA_VERSION
        assert schema_version(connection) == LATEST_SCHEMA_VERSION


def test_open_migrates_empty_database(database_path: Path) -> None:
    database_path.parent.mkdir(parents=True)
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("PRAGMA user_version = 0")

    database = SqliteDatabaseGateway(database_path).open(None)

    assert database.info().schema_version == LATEST_SCHEMA_VERSION
    assert table_names(database_path) >= EXPECTED_TABLES
    database.close()


def test_newer_schema_version_is_refused(database_path: Path) -> None:
    SqliteDatabaseGateway(database_path).create(None).close()
    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute(f"PRAGMA user_version = {LATEST_SCHEMA_VERSION + 1}")

    with pytest.raises(NewerSchemaError) as raised:
        SqliteDatabaseGateway(database_path).open(None)

    assert isinstance(raised.value, DatabaseError)
    assert raised.value.found == LATEST_SCHEMA_VERSION + 1


def test_foreign_keys_are_enforced_per_connection(database_path: Path) -> None:
    SqliteDatabaseGateway(database_path).create(None).close()

    with closing(open_connection(database_path, None)) as connection:
        enabled = connection.execute("PRAGMA foreign_keys").fetchone()
        journal = connection.execute("PRAGMA journal_mode").fetchone()

    assert enabled == {"foreign_keys": 1}
    assert journal == {"journal_mode": "wal"}

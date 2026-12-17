from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from atrox.domain.errors import BackupError, DatabaseError, DatabaseUnavailableError
from atrox.domain.ports import Database
from atrox.domain.value_objects import DatabaseEncryption
from atrox.infrastructure.persistence.database import SqliteDatabase
from atrox.infrastructure.persistence.gateway import SqliteDatabaseGateway
from atrox.infrastructure.persistence.migrations.migrator import LATEST_SCHEMA_VERSION
from tests.integration.persistence.persistence_support import make_tool, new_key

pytestmark = pytest.mark.integration


def tool_names(database: Database) -> list[str]:
    with database.unit_of_work() as uow:
        return [tool.name for tool in uow.tools.list_all()]


def add_tool(database: Database, name: str) -> None:
    with database.unit_of_work() as uow:
        uow.tools.add(make_tool(name))
        uow.commit()


class TestGateway:
    def test_reports_path_and_existence(self, database_path: Path) -> None:
        gateway = SqliteDatabaseGateway(database_path)

        assert gateway.path == database_path
        assert not gateway.exists()
        gateway.create(None).close()
        assert gateway.exists()

    def test_create_refuses_existing_file(self, database_path: Path) -> None:
        gateway = SqliteDatabaseGateway(database_path)
        gateway.create(None).close()

        with pytest.raises(DatabaseError):
            gateway.create(None)

    def test_open_missing_database_is_unavailable(self, database_path: Path) -> None:
        with pytest.raises(DatabaseUnavailableError):
            SqliteDatabaseGateway(database_path).open(None)

    def test_reopen_preserves_data(self, database_path: Path) -> None:
        gateway = SqliteDatabaseGateway(database_path)
        created = gateway.create(None)
        add_tool(created, "persisted")
        created.close()

        reopened = gateway.open(None)

        assert tool_names(reopened) == ["persisted"]
        reopened.close()

    def test_key_with_wrong_length_is_rejected(self, database_path: Path) -> None:
        with pytest.raises(DatabaseError):
            SqliteDatabaseGateway(database_path).create(bytearray(16))
        assert not database_path.exists()


class TestPlainDatabase:
    def test_info_describes_database(self, database: Database, database_path: Path) -> None:
        info = database.info()

        assert info.path == database_path
        assert info.encryption is DatabaseEncryption.NONE
        assert info.schema_version == LATEST_SCHEMA_VERSION
        assert info.size_bytes > 0

    def test_integrity_ok(self, database: Database) -> None:
        assert database.integrity_ok()

    def test_rekey_without_key_is_noop(self, database: Database) -> None:
        add_tool(database, "kept")

        database.rekey(None)

        assert tool_names(database) == ["kept"]

    def test_rekey_cannot_enable_encryption(self, database: Database) -> None:
        with pytest.raises(DatabaseError):
            database.rekey(new_key())

    def test_close_blocks_every_operation(self, database: Database, tmp_path: Path) -> None:
        database.close()

        with pytest.raises(DatabaseUnavailableError):
            database.info()
        with pytest.raises(DatabaseUnavailableError):
            database.backup_to(tmp_path / "backup.db")
        with pytest.raises(DatabaseUnavailableError):
            database.verify_backup(tmp_path / "backup.db")


class TestPlainBackup:
    def test_backup_round_trip(self, database: Database, tmp_path: Path) -> None:
        add_tool(database, "original")
        backup = tmp_path / "backups" / "atrox-backup.db"

        database.backup_to(backup)
        add_tool(database, "after-backup")
        database.restore_from(backup)

        assert database.verify_backup(backup)
        assert tool_names(database) == ["original"]
        assert database.integrity_ok()

    def test_backup_uses_rollback_journal(self, database: Database, tmp_path: Path) -> None:
        backup = tmp_path / "backup.db"

        database.backup_to(backup)

        with closing(sqlite3.connect(backup)) as connection:
            assert connection.execute("PRAGMA journal_mode").fetchone() == ("delete",)
        assert not backup.with_name("backup.db-wal").exists()

    def test_backup_refuses_to_overwrite(self, database: Database, tmp_path: Path) -> None:
        backup = tmp_path / "backup.db"
        backup.write_bytes(b"existing")

        with pytest.raises(BackupError):
            database.backup_to(backup)
        assert backup.read_bytes() == b"existing"

    def test_restore_keeps_pre_restore_copy(self, database: Database, database_path: Path, tmp_path: Path) -> None:
        add_tool(database, "before")
        backup = tmp_path / "backup.db"
        database.backup_to(backup)
        add_tool(database, "replaced")

        database.restore_from(backup)

        copies = list(database_path.parent.glob("atrox.db.pre-restore-*"))
        assert len(copies) == 1
        preserved = SqliteDatabaseGateway(copies[0]).open(None)
        assert tool_names(preserved) == ["before", "replaced"]
        preserved.close()

    def test_verify_rejects_invalid_sources(self, database: Database, tmp_path: Path) -> None:
        garbage = tmp_path / "garbage.db"
        garbage.write_bytes(b"not a database" * 100)
        foreign = tmp_path / "foreign.db"
        with closing(sqlite3.connect(foreign)) as connection:
            connection.execute("CREATE TABLE other (id INTEGER PRIMARY KEY)")

        assert not database.verify_backup(tmp_path / "missing.db")
        assert not database.verify_backup(garbage)
        assert not database.verify_backup(foreign)
        assert not database.verify_backup(tmp_path)

    def test_verify_rejects_backup_from_newer_schema(self, database: Database, tmp_path: Path) -> None:
        backup = tmp_path / "backup.db"
        database.backup_to(backup)
        with closing(sqlite3.connect(backup)) as connection:
            connection.execute(f"PRAGMA user_version = {LATEST_SCHEMA_VERSION + 1}")

        assert not database.verify_backup(backup)

    def test_restore_rejects_invalid_backup_and_keeps_data(self, database: Database, tmp_path: Path) -> None:
        add_tool(database, "kept")
        garbage = tmp_path / "garbage.db"
        garbage.write_bytes(b"\x00" * 4096)

        with pytest.raises(BackupError):
            database.restore_from(garbage)
        assert tool_names(database) == ["kept"]

    def test_restore_refuses_live_database_as_source(self, database: Database, database_path: Path) -> None:
        with pytest.raises(BackupError):
            database.restore_from(database_path)


def test_failed_restore_rolls_back_to_previous_database(
    database: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    add_tool(database, "backup-content")
    backup = tmp_path / "backup.db"
    database.backup_to(backup)
    add_tool(database, "current-content")
    monkeypatch.setattr(SqliteDatabase, "integrity_ok", lambda _self: False)

    with pytest.raises(BackupError):
        database.restore_from(backup)

    monkeypatch.undo()
    assert tool_names(database) == ["backup-content", "current-content"]
    assert database.integrity_ok()

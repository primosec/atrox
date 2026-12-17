from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import pytest

from atrox.domain.errors import DatabaseCorruptedError, DatabaseError, DatabaseUnavailableError
from atrox.domain.ports import Database
from atrox.domain.value_objects import DatabaseEncryption
from atrox.infrastructure.persistence import gateway as gateway_module
from atrox.infrastructure.persistence.connection import ENCRYPTION_AVAILABLE
from atrox.infrastructure.persistence.gateway import SqliteDatabaseGateway
from atrox.infrastructure.security.memory import wipe
from tests.integration.persistence.persistence_support import make_tool, new_key

pytestmark = [
    pytest.mark.security,
    pytest.mark.skipif(not ENCRYPTION_AVAILABLE, reason="SQLCipher indisponível neste ambiente"),
]

SQLITE_HEADER = b"SQLite format 3\x00"


@pytest.fixture
def database_path(tmp_path: Path) -> Path:
    return tmp_path / "data" / "atrox.db"


@pytest.fixture
def key() -> bytearray:
    return new_key()


@pytest.fixture
def database(database_path: Path, key: bytearray) -> Iterator[Database]:
    created = SqliteDatabaseGateway(database_path).create(key)
    with created.unit_of_work() as uow:
        uow.tools.add(make_tool("secret-tool"))
        uow.commit()
    yield created
    created.close()


def tool_names(database: Database) -> list[str]:
    with database.unit_of_work() as uow:
        return [tool.name for tool in uow.tools.list_all()]


def test_database_files_do_not_expose_header_or_content(database: Database, database_path: Path) -> None:
    stored_files = [path for path in database_path.parent.iterdir() if path.is_file()]

    assert database_path.read_bytes()[: len(SQLITE_HEADER)] != SQLITE_HEADER
    assert len(stored_files) >= 1
    assert all(b"secret-tool" not in path.read_bytes() for path in stored_files)


def test_plain_sqlite_cannot_read_encrypted_database(database: Database, database_path: Path) -> None:
    with closing(sqlite3.connect(database_path)) as connection, pytest.raises(sqlite3.DatabaseError):
        connection.execute("SELECT count(*) FROM sqlite_master").fetchone()


def test_info_reports_sqlcipher(database: Database) -> None:
    assert database.info().encryption is DatabaseEncryption.SQLCIPHER
    assert database.integrity_ok()


def test_wrong_key_is_rejected(database: Database, database_path: Path) -> None:
    with pytest.raises(DatabaseCorruptedError):
        SqliteDatabaseGateway(database_path).open(new_key())


def test_missing_key_is_rejected(database: Database, database_path: Path) -> None:
    with pytest.raises(DatabaseCorruptedError):
        SqliteDatabaseGateway(database_path).open(None)


def test_caller_can_wipe_its_key_after_open(database_path: Path, key: bytearray) -> None:
    SqliteDatabaseGateway(database_path).create(key).close()
    caller_copy = bytearray(key)

    opened = SqliteDatabaseGateway(database_path).open(caller_copy)
    wipe(caller_copy)

    assert caller_copy == bytearray(len(key))
    assert tool_names(opened) == []
    opened.close()


def test_rekey_replaces_key(database: Database, database_path: Path, key: bytearray) -> None:
    replacement = new_key()

    database.rekey(replacement)

    assert tool_names(database) == ["secret-tool"]
    with pytest.raises(DatabaseCorruptedError):
        SqliteDatabaseGateway(database_path).open(key)
    reopened = SqliteDatabaseGateway(database_path).open(replacement)
    assert tool_names(reopened) == ["secret-tool"]
    reopened.close()


def test_rekey_cannot_disable_encryption(database: Database) -> None:
    with pytest.raises(DatabaseError):
        database.rekey(None)


def test_backup_is_encrypted_and_verifiable(database: Database, tmp_path: Path) -> None:
    backup = tmp_path / "backup.db"

    database.backup_to(backup)

    assert backup.read_bytes()[: len(SQLITE_HEADER)] != SQLITE_HEADER
    assert database.verify_backup(backup)
    with closing(sqlite3.connect(backup)) as connection, pytest.raises(sqlite3.DatabaseError):
        connection.execute("SELECT count(*) FROM sqlite_master").fetchone()


def test_backup_from_other_key_fails_verification(database: Database, tmp_path: Path) -> None:
    other = SqliteDatabaseGateway(tmp_path / "other" / "atrox.db").create(new_key())
    foreign_backup = tmp_path / "foreign-backup.db"
    other.backup_to(foreign_backup)
    other.close()

    assert not database.verify_backup(foreign_backup)


def test_plain_backup_fails_verification_on_encrypted_database(database: Database, tmp_path: Path) -> None:
    plain = SqliteDatabaseGateway(tmp_path / "plain" / "atrox.db").create(None)
    plain_backup = tmp_path / "plain-backup.db"
    plain.backup_to(plain_backup)
    plain.close()

    assert not database.verify_backup(plain_backup)


def test_garbage_file_fails_verification(database: Database, tmp_path: Path) -> None:
    garbage = tmp_path / "garbage.db"
    garbage.write_bytes(bytes(range(256)) * 64)

    assert not database.verify_backup(garbage)


def test_restore_round_trip_keeps_encryption(database: Database, database_path: Path, tmp_path: Path) -> None:
    backup = tmp_path / "backup.db"
    database.backup_to(backup)
    with database.unit_of_work() as uow:
        uow.tools.add(make_tool("added-later"))
        uow.commit()

    database.restore_from(backup)

    assert tool_names(database) == ["secret-tool"]
    assert database.integrity_ok()
    safety_copies = list(database_path.parent.glob("atrox.db.pre-restore-*"))
    assert len(safety_copies) == 1
    assert safety_copies[0].read_bytes()[: len(SQLITE_HEADER)] != SQLITE_HEADER


def test_closed_database_refuses_use(database: Database) -> None:
    database.close()

    with pytest.raises(DatabaseUnavailableError):
        database.unit_of_work()
    with pytest.raises(DatabaseUnavailableError):
        database.rekey(new_key())


def test_encrypted_creation_requires_sqlcipher(
    database_path: Path, key: bytearray, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gateway_module, "ENCRYPTION_AVAILABLE", False)

    with pytest.raises(DatabaseUnavailableError):
        SqliteDatabaseGateway(database_path).create(key)
    assert not database_path.exists()

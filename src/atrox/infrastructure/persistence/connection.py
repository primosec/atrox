from __future__ import annotations

import contextlib
import sqlite3
from pathlib import Path
from typing import Any

from atrox.domain.errors import DatabaseCorruptedError, DatabaseError, DatabaseUnavailableError

try:
    from sqlcipher3 import dbapi2 as _sqlcipher_driver

    sqlcipher: Any = _sqlcipher_driver
except ImportError:
    sqlcipher = None

Connection = sqlite3.Connection

ENCRYPTION_AVAILABLE = sqlcipher is not None
CASEFOLD_FUNCTION = "atrox_casefold"
BUSY_TIMEOUT_MILLISECONDS = 5_000
UNREADABLE_DATABASE_MESSAGE = "Banco ilegível: chave incorreta ou arquivo corrompido"
RAW_KEY_LENGTH_BYTES = 32

_DRIVERS: tuple[Any, ...] = (sqlite3, sqlcipher) if sqlcipher is not None else (sqlite3,)
DRIVER_ERRORS: tuple[type[Exception], ...] = tuple(driver.Error for driver in _DRIVERS)
OPERATIONAL_ERRORS: tuple[type[Exception], ...] = tuple(driver.OperationalError for driver in _DRIVERS)
INTEGRITY_ERRORS: tuple[type[Exception], ...] = tuple(driver.IntegrityError for driver in _DRIVERS)

_WRITABLE_PRAGMAS: tuple[str, ...] = (
    "PRAGMA foreign_keys = ON",
    "PRAGMA journal_mode = WAL",
    f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MILLISECONDS}",
    "PRAGMA secure_delete = ON",
    "PRAGMA trusted_schema = OFF",
)
_READ_ONLY_PRAGMAS: tuple[str, ...] = (
    "PRAGMA foreign_keys = ON",
    f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MILLISECONDS}",
    "PRAGMA trusted_schema = OFF",
)
_CIPHER_HARDENING_PRAGMAS: tuple[str, ...] = (
    "PRAGMA cipher_log_level = NONE",
    "PRAGMA cipher_memory_security = ON",
)


def open_connection(path: Path, key: bytearray | None, *, read_only: bool = False) -> Connection:
    if key is not None:
        ensure_raw_key(key)
    connection = _connect(path, key is not None, read_only)
    try:
        _prepare(connection, key, read_only)
    except BaseException:
        connection.close()
        raise
    return connection


def ensure_raw_key(key: bytearray) -> None:
    if len(key) != RAW_KEY_LENGTH_BYTES:
        raise DatabaseError(f"A chave do banco deve ter exatamente {RAW_KEY_LENGTH_BYTES} bytes")


def keying_statement(pragma: str, key: bytearray) -> str:
    return f"PRAGMA {pragma} = \"x'{key.hex()}'\""


def query_scalar(connection: Connection, sql: str) -> Any:
    row = connection.execute(sql).fetchone()
    return None if row is None else first_column(row)


def first_column(row: Any) -> Any:
    if isinstance(row, dict):
        return next(iter(row.values()))
    return row[0]


def dictionary_row(cursor: Any, row: tuple[Any, ...]) -> dict[str, Any]:
    return {column[0]: value for column, value in zip(cursor.description, row, strict=True)}


def _connect(path: Path, encrypted: bool, read_only: bool) -> Connection:
    driver = _driver_for(encrypted)
    target, uri = (path.resolve().as_uri() + "?mode=ro", True) if read_only else (str(path), False)
    try:
        connection: Connection = driver.connect(target, uri=uri, isolation_level=None)
    except DRIVER_ERRORS as error:
        raise DatabaseUnavailableError(f"Não foi possível abrir o banco de dados: {path.name}") from error
    return connection


def _driver_for(encrypted: bool) -> Any:
    if not encrypted:
        return sqlite3
    if sqlcipher is None:
        raise DatabaseUnavailableError(
            "SQLCipher indisponível: o banco é criptografado e o módulo sqlcipher3 não está instalado"
        )
    return sqlcipher


def _prepare(connection: Connection, key: bytearray | None, read_only: bool) -> None:
    try:
        if key is not None:
            _apply_key(connection, key)
        _validate_readable(connection)
        for statement in _READ_ONLY_PRAGMAS if read_only else _WRITABLE_PRAGMAS:
            connection.execute(statement)
    except OPERATIONAL_ERRORS as error:
        if _is_not_a_database(error):
            raise DatabaseCorruptedError(UNREADABLE_DATABASE_MESSAGE) from error
        raise DatabaseUnavailableError("Banco de dados indisponível ou bloqueado por outro processo") from error
    except DRIVER_ERRORS as error:
        raise DatabaseCorruptedError(UNREADABLE_DATABASE_MESSAGE) from error
    connection.row_factory = dictionary_row
    connection.create_function(CASEFOLD_FUNCTION, 1, _casefold, deterministic=True)


def _apply_key(connection: Connection, key: bytearray) -> None:
    connection.execute(keying_statement("key", key))
    for statement in _CIPHER_HARDENING_PRAGMAS:
        with contextlib.suppress(*DRIVER_ERRORS):
            connection.execute(statement)


def _validate_readable(connection: Connection) -> None:
    connection.execute("SELECT count(*) FROM sqlite_master").fetchone()


def _is_not_a_database(error: Exception) -> bool:
    return "not a database" in str(error).lower()


def _casefold(value: object) -> str | None:
    return value.casefold() if isinstance(value, str) else None

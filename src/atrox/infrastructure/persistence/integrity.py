from __future__ import annotations

from atrox.infrastructure.persistence.connection import Connection, first_column

INTEGRITY_OK = "ok"


def passes_integrity_checks(connection: Connection, encrypted: bool) -> bool:
    if not passes_quick_check(connection):
        return False
    return passes_cipher_check(connection) if encrypted else True


def passes_quick_check(connection: Connection) -> bool:
    results = [first_column(row) for row in connection.execute("PRAGMA quick_check").fetchall()]
    return results == [INTEGRITY_OK]


def passes_cipher_check(connection: Connection) -> bool:
    return not connection.execute("PRAGMA cipher_integrity_check").fetchall()


def has_catalog_schema(connection: Connection) -> bool:
    row = connection.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'tools'").fetchone()
    return row is not None

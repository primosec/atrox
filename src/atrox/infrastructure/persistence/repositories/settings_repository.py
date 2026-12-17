from __future__ import annotations

from atrox.infrastructure.persistence.connection import Connection
from atrox.infrastructure.persistence.sql import SqlExecutor

ENTITY_NAME = "Configuração interna"

_UPSERT_SETTING = """
    INSERT INTO app_settings (key, value) VALUES (?, ?)
    ON CONFLICT (key) DO UPDATE SET value = excluded.value
"""


class SqliteKeyValueRepository:
    def __init__(self, connection: Connection) -> None:
        self._sql = SqlExecutor(connection, ENTITY_NAME)

    def get(self, key: str) -> str | None:
        value = self._sql.fetch_scalar("SELECT value FROM app_settings WHERE key = ?", (key,))
        return None if value is None else str(value)

    def set(self, key: str, value: str) -> None:
        self._sql.execute(_UPSERT_SETTING, (key, value), identifier=key)

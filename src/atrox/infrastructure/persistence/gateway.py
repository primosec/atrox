from __future__ import annotations

from pathlib import Path

from atrox.domain.errors import DatabaseCorruptedError, DatabaseError, DatabaseUnavailableError
from atrox.domain.ports import Database
from atrox.infrastructure.persistence.connection import ENCRYPTION_AVAILABLE, ensure_raw_key
from atrox.infrastructure.persistence.database import SqliteDatabase
from atrox.infrastructure.persistence.database_files import remove_database_files
from atrox.infrastructure.platform.files import create_private_file, restrict_file

SQLCIPHER_UNAVAILABLE_MESSAGE = "SQLCipher indisponível: não é possível criar ou abrir um banco criptografado"


class SqliteDatabaseGateway:
    def __init__(self, path: Path) -> None:
        self._path = path

    @property
    def encryption_available(self) -> bool:
        return ENCRYPTION_AVAILABLE

    @property
    def path(self) -> Path:
        return self._path

    def exists(self) -> bool:
        return self._path.exists()

    def create(self, key: bytearray | None) -> Database:
        self._ensure_key_supported(key)
        if self._path.exists():
            raise DatabaseError(f"Já existe um banco de dados em {self._path}")
        create_private_file(self._path)
        database = SqliteDatabase(self._path, key)
        try:
            database.migrate()
        except BaseException:
            database.close()
            remove_database_files(self._path)
            raise
        return database

    def open(self, key: bytearray | None) -> Database:
        self._ensure_key_supported(key)
        if not self._path.is_file():
            raise DatabaseUnavailableError(f"Banco de dados não encontrado em {self._path}")
        restrict_file(self._path)
        database = SqliteDatabase(self._path, key)
        try:
            database.migrate()
            if not database.integrity_ok():
                raise DatabaseCorruptedError("O banco de dados falhou na verificação de integridade")
        except BaseException:
            database.close()
            raise
        return database

    @staticmethod
    def _ensure_key_supported(key: bytearray | None) -> None:
        if key is None:
            return
        if not ENCRYPTION_AVAILABLE:
            raise DatabaseUnavailableError(SQLCIPHER_UNAVAILABLE_MESSAGE)
        ensure_raw_key(key)

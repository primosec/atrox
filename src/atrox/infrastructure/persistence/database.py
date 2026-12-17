from __future__ import annotations

import threading
from contextlib import closing
from pathlib import Path

from atrox.domain.errors import BackupError, DatabaseError, DatabaseUnavailableError
from atrox.domain.ports import Clock, DatabaseInfo, UnitOfWork
from atrox.domain.value_objects import DatabaseEncryption
from atrox.infrastructure.persistence.backup import RECOVERABLE_ERRORS, is_valid_backup, write_backup
from atrox.infrastructure.persistence.connection import (
    Connection,
    ensure_raw_key,
    keying_statement,
    open_connection,
)
from atrox.infrastructure.persistence.database_files import database_size_bytes, remove_companion_files
from atrox.infrastructure.persistence.integrity import passes_integrity_checks
from atrox.infrastructure.persistence.migrations.migrator import apply_migrations, schema_version
from atrox.infrastructure.persistence.sql import translated_driver_errors
from atrox.infrastructure.persistence.unit_of_work import SqliteUnitOfWork
from atrox.infrastructure.platform.clock import SystemClock
from atrox.infrastructure.platform.files import replace_with_private_copy
from atrox.infrastructure.security.memory import private_copy, wipe

PRE_RESTORE_MARKER = "pre-restore"
REKEY_SCOPE = "troca de chave do banco"
CLOSED_DATABASE_MESSAGE = "O banco de dados está fechado"


class SqliteDatabase:
    def __init__(self, path: Path, key: bytearray | None, clock: Clock | None = None) -> None:
        self._path = path
        self._encrypted = key is not None
        self._key = private_copy(key)
        self._clock = clock or SystemClock()
        self._lock = threading.RLock()
        self._closed = False

    @property
    def path(self) -> Path:
        return self._path

    @property
    def encryption(self) -> DatabaseEncryption:
        return DatabaseEncryption.SQLCIPHER if self._encrypted else DatabaseEncryption.NONE

    def unit_of_work(self) -> UnitOfWork:
        self._ensure_open()
        return SqliteUnitOfWork(self._connect)

    def migrate(self) -> int:
        with closing(self._connect()) as connection:
            return apply_migrations(connection)

    def info(self) -> DatabaseInfo:
        with closing(self._connect()) as connection, translated_driver_errors("banco de dados"):
            version = schema_version(connection)
        return DatabaseInfo(
            path=self._path,
            encryption=self.encryption,
            size_bytes=database_size_bytes(self._path),
            schema_version=version,
        )

    def integrity_ok(self) -> bool:
        self._ensure_open()
        try:
            with closing(self._connect()) as connection:
                return passes_integrity_checks(connection, self._encrypted)
        except RECOVERABLE_ERRORS:
            return False

    def rekey(self, new_key: bytearray | None) -> None:
        with self._lock:
            self._ensure_open()
            if (new_key is None) == self._encrypted:
                raise DatabaseError("Não é possível alternar entre banco criptografado e não criptografado")
            if new_key is None:
                return
            ensure_raw_key(new_key)
            with closing(self._connect()) as connection, translated_driver_errors(REKEY_SCOPE):
                connection.execute(keying_statement("rekey", new_key))
            self._replace_key(new_key)
            self._ensure_key_opens_database()

    def backup_to(self, destination: Path) -> None:
        with self._lock, closing(self._connect()) as connection:
            write_backup(connection, destination, self._key)

    def verify_backup(self, source: Path) -> bool:
        with self._lock:
            self._ensure_open()
            return is_valid_backup(source, self._key)

    def restore_from(self, source: Path) -> None:
        with self._lock:
            self._ensure_restorable(source)
            safety_copy = self._pre_restore_path()
            self.backup_to(safety_copy)
            try:
                self._install(source)
            except RECOVERABLE_ERRORS as error:
                self._roll_back(safety_copy, error)

    def close(self) -> None:
        with self._lock:
            wipe(self._key)
            self._key = None
            self._closed = True

    def _connect(self) -> Connection:
        with self._lock:
            self._ensure_open()
            return open_connection(self._path, self._key)

    def _ensure_open(self) -> None:
        if self._closed:
            raise DatabaseUnavailableError(CLOSED_DATABASE_MESSAGE)

    def _ensure_key_opens_database(self) -> None:
        self._connect().close()

    def _replace_key(self, new_key: bytearray) -> None:
        wipe(self._key)
        self._key = private_copy(new_key)

    def _ensure_restorable(self, source: Path) -> None:
        self._ensure_open()
        if source.resolve() == self._path.resolve():
            raise BackupError("O backup selecionado é o próprio banco em uso")
        if not is_valid_backup(source, self._key):
            raise BackupError("Backup inválido, corrompido ou criado com outra senha")

    def _pre_restore_path(self) -> Path:
        stamp = self._clock.now().strftime("%Y%m%d-%H%M%S-%f")
        return self._path.with_name(f"{self._path.name}.{PRE_RESTORE_MARKER}-{stamp}")

    def _install(self, source: Path) -> None:
        replace_with_private_copy(source, self._path)
        remove_companion_files(self._path)
        self.migrate()
        if not self.integrity_ok():
            raise BackupError("O banco restaurado falhou na verificação de integridade")

    def _roll_back(self, safety_copy: Path, cause: Exception) -> None:
        try:
            replace_with_private_copy(safety_copy, self._path)
            remove_companion_files(self._path)
        except OSError as rollback_error:
            raise BackupError(
                f"Falha ao restaurar e ao reverter; a cópia de segurança está em {safety_copy}"
            ) from rollback_error
        raise BackupError("Falha ao restaurar o backup; o banco anterior foi mantido") from cause

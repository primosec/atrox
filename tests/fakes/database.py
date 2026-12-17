from __future__ import annotations

from pathlib import Path

from atrox.domain.errors import BackupError, DatabaseCorruptedError, DatabaseError, DatabaseUnavailableError
from atrox.domain.ports import DatabaseInfo, UnitOfWork
from atrox.domain.value_objects import DatabaseEncryption
from tests.fakes.unit_of_work import BackupImage, InMemoryStorage, InMemoryUnitOfWork

FAKE_DATABASE_PATH = Path("/fake/data/atrox.db")
FAKE_SCHEMA_VERSION = 1
FAKE_BACKUP_CONTENT = b"atrox-fake-backup"


def _copy_key(key: bytearray | None) -> bytes | None:
    return None if key is None else bytes(key)


class InMemoryDatabase:
    def __init__(self, storage: InMemoryStorage, path: Path = FAKE_DATABASE_PATH) -> None:
        self.storage = storage
        self._path = path
        self.closed = False
        self.rekeyed_with: list[bytes | None] = []
        self.restored_from: list[Path] = []
        self.corrupted_backups: set[Path] = set()

    @property
    def encryption(self) -> DatabaseEncryption:
        return DatabaseEncryption.NONE if self.storage.key is None else DatabaseEncryption.SQLCIPHER

    def unit_of_work(self) -> UnitOfWork:
        self._require_open()
        return InMemoryUnitOfWork(self.storage)

    def info(self) -> DatabaseInfo:
        self._require_open()
        return DatabaseInfo(
            path=self._path,
            encryption=self.encryption,
            size_bytes=4_096 * (1 + len(self.storage.tables.tools)),
            schema_version=FAKE_SCHEMA_VERSION,
        )

    def integrity_ok(self) -> bool:
        self._require_open()
        return self.storage.integrity_ok

    def rekey(self, new_key: bytearray | None) -> None:
        self._require_open()
        copied = _copy_key(new_key)
        self.storage.key = copied
        self.rekeyed_with.append(copied)

    def backup_to(self, destination: Path) -> None:
        self._require_open()
        if destination.exists():
            raise BackupError(f"Destino já existe: {destination}")
        if not destination.parent.is_dir():
            raise BackupError(f"Diretório de destino inexistente: {destination.parent}")
        destination.write_bytes(FAKE_BACKUP_CONTENT)
        self.storage.backups[destination] = BackupImage(tables=self.storage.tables.copy(), key=self.storage.key)

    def verify_backup(self, source: Path) -> bool:
        self._require_open()
        image = self.storage.backups.get(source)
        if image is None or source in self.corrupted_backups:
            return False
        return image.key == self.storage.key

    def restore_from(self, source: Path) -> None:
        self._require_open()
        image = self.storage.backups.get(source)
        if image is None:
            raise BackupError(f"Backup inexistente: {source}")
        self.storage.tables = image.tables.copy()
        self.restored_from.append(source)

    def close(self) -> None:
        self.closed = True

    def _require_open(self) -> None:
        if self.closed:
            raise DatabaseUnavailableError("Banco de dados fechado")


class InMemoryDatabaseGateway:
    def __init__(self, path: Path = FAKE_DATABASE_PATH, *, encryption_available: bool = True) -> None:
        self._path = path
        self._encryption_available = encryption_available
        self.storage: InMemoryStorage | None = None
        self.created_keys: list[bytes | None] = []
        self.opened_keys: list[bytes | None] = []
        self.handles: list[InMemoryDatabase] = []

    @property
    def encryption_available(self) -> bool:
        return self._encryption_available

    @property
    def path(self) -> Path:
        return self._path

    @property
    def current(self) -> InMemoryDatabase:
        if not self.handles:
            raise DatabaseUnavailableError("Nenhum banco aberto")
        return self.handles[-1]

    def exists(self) -> bool:
        return self.storage is not None

    def create(self, key: bytearray | None) -> InMemoryDatabase:
        if self.storage is not None:
            raise DatabaseError("O banco de dados já existe")
        copied = _copy_key(key)
        self.created_keys.append(copied)
        self.storage = InMemoryStorage(key=copied)
        return self._new_handle(self.storage)

    def open(self, key: bytearray | None) -> InMemoryDatabase:
        if self.storage is None:
            raise DatabaseUnavailableError("O banco de dados não existe")
        copied = _copy_key(key)
        self.opened_keys.append(copied)
        if copied != self.storage.key:
            raise DatabaseCorruptedError("Chave incorreta ou banco corrompido")
        return self._new_handle(self.storage)

    def _new_handle(self, storage: InMemoryStorage) -> InMemoryDatabase:
        handle = InMemoryDatabase(storage, self._path)
        self.handles.append(handle)
        return handle

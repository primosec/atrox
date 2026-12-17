from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from atrox.application.common.paths import AppPaths
from atrox.application.dto import BackupResult
from atrox.application.services.audit_service import AuditService
from atrox.application.session import Session
from atrox.domain.errors import BackupError, ConfirmationRequiredError
from atrox.domain.ports import Clock, ExportStore
from atrox.domain.value_objects import AuditEventType, DatabaseEncryption

LAST_BACKUP_KEY = "last_backup_at"
CATALOG_EXPORT_VERSION = 1


class BackupService:
    def __init__(
        self,
        session: Session,
        paths: AppPaths,
        exports: ExportStore,
        clock: Clock,
        audit: AuditService,
    ) -> None:
        self._session = session
        self._paths = paths
        self._exports = exports
        self._clock = clock
        self._audit = audit

    def create(self) -> BackupResult:
        created_at = self._clock.now()
        destination = self._paths.backups_dir / f"atrox-{created_at.strftime('%Y%m%d-%H%M%S-%f')}.db"
        if destination.exists():
            raise BackupError(f"Já existe um backup com este nome: {destination.name}")
        database = self._session.database
        database.backup_to(destination)
        if not database.verify_backup(destination):
            raise BackupError("O backup foi criado, mas falhou na verificação de integridade")
        encrypted = database.info().encryption is DatabaseEncryption.SQLCIPHER
        with self._session.unit_of_work() as uow:
            uow.settings.set(LAST_BACKUP_KEY, created_at.isoformat())
            self._audit.record(
                AuditEventType.BACKUP_CREATED,
                "Backup criado",
                {"path": str(destination), "encrypted": str(encrypted).lower()},
                uow=uow,
            )
            uow.commit()
        return BackupResult(path=destination, encrypted=encrypted, created_at=created_at)

    def last_backup_at(self) -> datetime | None:
        with self._session.unit_of_work() as uow:
            raw = uow.settings.get(LAST_BACKUP_KEY)
        return datetime.fromisoformat(raw) if raw else None

    def verify(self, source: Path) -> bool:
        return self._session.database.verify_backup(source)

    def restore(self, source: Path, *, confirmed: bool) -> None:
        if not confirmed:
            raise ConfirmationRequiredError("substituir o banco atual pelo backup selecionado")
        database = self._session.database
        if not database.verify_backup(source):
            raise BackupError("Backup inválido, corrompido ou criado com outra senha")
        database.restore_from(source)
        self._audit.record(AuditEventType.BACKUP_RESTORED, "Backup restaurado", {"source": str(source)})

    def export_catalog(self) -> Path:
        exported_at = self._clock.now()
        with self._session.unit_of_work() as uow:
            categories = {category.id: category.slug for category in uow.categories.list()}
            tools = [
                {
                    "name": tool.name,
                    "category": categories.get(tool.category_id, ""),
                    "language": tool.language.value,
                    "version": tool.version,
                    "root_path": str(tool.root_path),
                    "entrypoint": str(tool.entrypoint) if tool.entrypoint else "",
                    "content_hash": str(tool.content_hash) if tool.content_hash else "",
                    "risk_level": tool.risk_level.value,
                    "tags": sorted(tool.tags),
                    "favorite": tool.favorite,
                }
                for tool in uow.tools.list_all()
            ]
        document = {
            "format": "atrox-catalog",
            "version": CATALOG_EXPORT_VERSION,
            "exported_at": exported_at.isoformat(),
            "tools": tools,
        }
        path = self._exports.write(
            f"catalog-{exported_at.strftime('%Y%m%d-%H%M%S')}.json",
            json.dumps(document, ensure_ascii=False, indent=2),
        )
        self._audit.record(AuditEventType.CATALOG_EXPORTED, "Catálogo exportado sem segredos", {"path": str(path)})
        return path

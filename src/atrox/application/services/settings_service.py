from __future__ import annotations

from dataclasses import fields

from atrox.application.services.audit_service import AuditService
from atrox.application.settings import AppSettings, SettingsStore
from atrox.domain.value_objects import AuditEventType


class SettingsService:
    def __init__(self, store: SettingsStore, audit: AuditService) -> None:
        self._store = store
        self._audit = audit

    def current(self) -> AppSettings:
        return self._store.load()

    def update(self, settings: AppSettings) -> AppSettings:
        previous = self._store.load()
        changed = [
            section.name
            for section in fields(AppSettings)
            if getattr(previous, section.name) != getattr(settings, section.name)
        ]
        if not changed:
            return previous
        self._store.save(settings)
        self._audit.record(
            AuditEventType.CONFIG_CHANGED,
            "Configurações alteradas",
            {"sections": ",".join(changed)},
        )
        return settings

from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence

from atrox.application.session import Session
from atrox.domain.entities import AuditEvent
from atrox.domain.errors import AtroxError
from atrox.domain.ports import Clock, UnitOfWork
from atrox.domain.services import SecretRedactor
from atrox.domain.value_objects import AuditEventType

AUDIT_LOGGER_NAME = "atrox.audit"


class AuditService:
    def __init__(self, session: Session, clock: Clock, redactor: SecretRedactor) -> None:
        self._session = session
        self._clock = clock
        self._redactor = redactor
        self._logger = logging.getLogger(AUDIT_LOGGER_NAME)

    def build(
        self,
        event_type: AuditEventType,
        message: str,
        details: Mapping[str, str] | None = None,
    ) -> AuditEvent:
        return AuditEvent(
            event_type=event_type,
            occurred_at=self._clock.now(),
            message=self._redactor.redact_text(message),
            details=self._redactor.redact_mapping(details or {}),
        )

    def record(
        self,
        event_type: AuditEventType,
        message: str,
        details: Mapping[str, str] | None = None,
        uow: UnitOfWork | None = None,
    ) -> AuditEvent:
        event = self.build(event_type, message, details)
        self._logger.info(
            "%s %s %s",
            event.event_type.value,
            event.message,
            dict(event.details),
            extra={"audit_event": event.event_type.value},
        )
        if uow is not None:
            return uow.audit.add(event)
        if not self._session.is_open:
            return event
        try:
            with self._session.unit_of_work() as scoped:
                stored = scoped.audit.add(event)
                scoped.commit()
                return stored
        except AtroxError:
            self._logger.exception("Falha ao persistir evento de auditoria %s", event.event_type.value)
            return event

    def recent(self, limit: int = 50) -> Sequence[AuditEvent]:
        with self._session.unit_of_work() as uow:
            return uow.audit.recent(limit)

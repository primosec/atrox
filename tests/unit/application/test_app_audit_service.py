from __future__ import annotations

import logging

import pytest

from atrox.domain.services import REDACTED
from atrox.domain.value_objects import AuditEventType
from tests.fakes import DEFAULT_NOW, ServiceGraph


def test_record_redacts_message_and_details(app: ServiceGraph) -> None:
    event = app.audit.record(
        AuditEventType.CONFIG_CHANGED,
        "token=abc123 aplicado",
        {"password": "hunter2", "command": "tool --api-key=k-1", "path": "/opt/tools"},
    )

    assert event.message == f"token={REDACTED} aplicado"
    assert dict(event.details) == {"password": REDACTED, "command": f"tool --api-key={REDACTED}", "path": "/opt/tools"}


def test_record_persists_event_when_session_is_open(app: ServiceGraph) -> None:
    stored = app.audit.record(AuditEventType.CONFIG_CHANGED, "alterado")

    assert stored.id is not None
    assert app.audit.recent(1)[0] == stored


def test_record_uses_clock_time(app: ServiceGraph) -> None:
    app.infra.clock.advance(minutes=3)

    event = app.audit.record(AuditEventType.CONFIG_CHANGED, "alterado")

    assert event.occurred_at == app.infra.clock.now()
    assert event.occurred_at != DEFAULT_NOW


def test_record_with_closed_session_returns_unsaved_event(services: ServiceGraph) -> None:
    event = services.audit.record(AuditEventType.LOGIN_FAILED, "falha", {"secret": "x"})

    assert event.id is None
    assert event.details["secret"] == REDACTED


def test_record_with_explicit_unit_of_work_does_not_commit_on_its_own(app: ServiceGraph) -> None:
    with app.session.unit_of_work() as uow:
        app.audit.record(AuditEventType.CONFIG_CHANGED, "pendente", uow=uow)

    assert all(event.message != "pendente" for event in app.audit.recent(50))


def test_record_survives_storage_failure(app: ServiceGraph) -> None:
    app.infra.database.close()

    event = app.audit.record(AuditEventType.CONFIG_CHANGED, "sem banco")

    assert event.id is None


def test_record_emits_redacted_log_line(app: ServiceGraph, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="atrox.audit"):
        app.audit.record(AuditEventType.CONFIG_CHANGED, "password=hunter2")

    assert "hunter2" not in caplog.text
    assert REDACTED in caplog.text


def test_recent_returns_newest_first_with_limit(app: ServiceGraph) -> None:
    for index in range(3):
        app.audit.record(AuditEventType.CONFIG_CHANGED, f"evento {index}")

    recent = app.audit.recent(2)

    assert [event.message for event in recent] == ["evento 2", "evento 1"]

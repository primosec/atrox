from __future__ import annotations

from dataclasses import replace

from atrox.application.settings import AppSettings, InterfaceSettings, ScannerSettings, SecuritySettings
from atrox.domain.value_objects import AuditEventType
from tests.fakes import ServiceGraph


def test_current_returns_stored_settings(app: ServiceGraph) -> None:
    assert app.settings.current() == AppSettings()


def test_update_without_changes_does_not_save_or_audit(app: ServiceGraph) -> None:
    before = app.audit_types()

    result = app.settings.update(AppSettings())

    assert result == AppSettings()
    assert app.infra.settings_store.saved == []
    assert app.audit_types() == before


def test_update_saves_and_audits_only_changed_sections(app: ServiceGraph) -> None:
    changed = replace(
        AppSettings(),
        interface=InterfaceSettings(theme="light"),
        security=SecuritySettings(idle_lock_minutes=5),
    )

    result = app.settings.update(changed)

    assert result == changed
    assert app.infra.settings_store.saved == [changed]
    event = app.audit.recent(1)[0]
    assert event.event_type is AuditEventType.CONFIG_CHANGED
    assert event.details == {"sections": "interface,security"}


def test_update_detects_nested_value_change(app: ServiceGraph) -> None:
    changed = replace(AppSettings(), scanner=ScannerSettings(max_depth=5))

    app.settings.update(changed)

    assert app.audit.recent(1)[0].details["sections"] == "scanner"
    assert app.settings.current().scanner.max_depth == 5


def test_update_with_closed_session_still_saves(services: ServiceGraph) -> None:
    changed = replace(AppSettings(), interface=InterfaceSettings(theme="light"))

    services.settings.update(changed)

    assert services.settings.current() == changed

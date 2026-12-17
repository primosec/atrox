from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from atrox.domain.errors import DomainValidationError, DuplicateEntityError, EntityNotFoundError
from atrox.domain.ports import UnitOfWork
from atrox.domain.value_objects import AuditEventType, LabPurpose, Language, RiskLevel
from tests.integration.persistence.persistence_support import (
    make_audit_event,
    make_directory,
    make_execution,
    make_lab,
    make_profile,
    make_report,
    make_tool,
)

pytestmark = pytest.mark.integration


class TestLabRepository:
    def test_round_trip_lookup_and_count(self, uow: UnitOfWork) -> None:
        stored = uow.labs.add(make_lab())

        assert stored.id is not None
        assert uow.labs.get(stored.id) == stored
        assert uow.labs.get_by_name("lab-alpha") == stored
        assert uow.labs.get_by_name("missing") is None
        assert uow.labs.count() == 1

    def test_list_orders_by_name(self, uow: UnitOfWork) -> None:
        uow.labs.add(make_lab("zulu"))
        uow.labs.add(make_lab("Bravo", LabPurpose.MALWARE_ANALYSIS))

        assert [lab.name for lab in uow.labs.list()] == ["Bravo", "zulu"]

    def test_name_is_unique(self, uow: UnitOfWork) -> None:
        uow.labs.add(make_lab())

        with pytest.raises(DuplicateEntityError):
            uow.labs.add(make_lab())

    def test_delete(self, uow: UnitOfWork) -> None:
        stored = uow.labs.add(make_lab())

        uow.labs.delete(stored.id or 0)

        assert uow.labs.count() == 0
        with pytest.raises(EntityNotFoundError):
            uow.labs.delete(stored.id or 0)

    @pytest.mark.parametrize("purpose", list(LabPurpose))
    def test_every_purpose_is_accepted_by_schema(self, uow: UnitOfWork, purpose: LabPurpose) -> None:
        stored = uow.labs.add(make_lab(purpose=purpose))

        assert uow.labs.get(stored.id or 0) == stored


class TestAuditRepository:
    def test_round_trip_preserves_details(self, uow: UnitOfWork) -> None:
        stored = uow.audit.add(make_audit_event())

        assert stored.id is not None
        assert uow.audit.recent(1) == [stored]
        assert dict(stored.details) == {"origem": "teste", "tentativa": "0"}

    def test_recent_orders_newest_first_and_limits(self, uow: UnitOfWork) -> None:
        older = uow.audit.add(make_audit_event(1))
        newer = uow.audit.add(make_audit_event(2))
        uow.audit.add(make_audit_event(0))

        assert [event.id for event in uow.audit.recent(2)] == [newer.id, older.id]

    def test_rejects_entity_with_identifier(self, uow: UnitOfWork) -> None:
        with pytest.raises(DomainValidationError):
            uow.audit.add(replace(make_audit_event(), id=3))

    @pytest.mark.parametrize("event_type", list(AuditEventType))
    def test_every_event_type_is_accepted_by_schema(self, uow: UnitOfWork, event_type: AuditEventType) -> None:
        stored = uow.audit.add(make_audit_event(event_type=event_type))

        assert uow.audit.recent(1)[0].event_type is stored.event_type


class TestReportRepository:
    def test_round_trip_with_references(self, uow: UnitOfWork) -> None:
        tool = uow.tools.add(make_tool())
        profile = uow.profiles.add(make_profile())
        execution = uow.executions.add(make_execution(tool.id or 0, profile.id or 0))

        stored = uow.reports.add(make_report(tool_id=tool.id, execution_id=execution.id))

        assert stored.id is not None
        assert uow.reports.get(stored.id) == stored
        assert uow.reports.get(404) is None

    def test_recent_orders_newest_first(self, uow: UnitOfWork) -> None:
        first = uow.reports.add(make_report(1))
        second = uow.reports.add(make_report(2))

        assert [report.id for report in uow.reports.recent(5)] == [second.id, first.id]

    def test_deleting_tool_keeps_report_without_reference(self, uow: UnitOfWork) -> None:
        tool = uow.tools.add(make_tool(language=Language.SHELL, risk_level=RiskLevel.CRITICAL))
        stored = uow.reports.add(make_report(tool_id=tool.id))

        uow.tools.delete(tool.id or 0)

        reloaded = uow.reports.get(stored.id or 0)
        assert reloaded is not None
        assert reloaded.tool_id is None


class TestWatchedDirectoryRepository:
    def test_round_trip_and_lookup_by_path(self, uow: UnitOfWork) -> None:
        stored = uow.directories.add(make_directory())

        assert stored.id is not None
        assert uow.directories.get(stored.id) == stored
        assert uow.directories.get_by_path(Path("/srv/tools")) == stored
        assert uow.directories.get_by_path(Path("/srv/other")) is None

    def test_list_and_delete(self, uow: UnitOfWork) -> None:
        second = uow.directories.add(make_directory("/srv/zeta"))
        first = uow.directories.add(make_directory("/srv/alpha"))

        assert uow.directories.list() == [first, second]
        uow.directories.delete(first.id or 0)
        assert uow.directories.list() == [second]
        with pytest.raises(EntityNotFoundError):
            uow.directories.delete(first.id or 0)

    def test_path_is_unique(self, uow: UnitOfWork) -> None:
        uow.directories.add(make_directory())

        with pytest.raises(DuplicateEntityError):
            uow.directories.add(make_directory())


class TestKeyValueRepository:
    def test_missing_key_returns_none(self, uow: UnitOfWork) -> None:
        assert uow.settings.get("last_backup_at") is None

    def test_set_inserts_and_overwrites(self, uow: UnitOfWork) -> None:
        uow.settings.set("last_backup_at", "2026-01-01T00:00:00+00:00")
        uow.settings.set("last_backup_at", "2026-02-01T00:00:00+00:00")

        assert uow.settings.get("last_backup_at") == "2026-02-01T00:00:00+00:00"

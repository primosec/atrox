from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from pathlib import Path, PurePath
from typing import Any

import pytest

from atrox.application.dto import ManualToolRegistration, ToolUpdate
from atrox.domain.entities import ExecutionRecord, Tool
from atrox.domain.errors import DomainValidationError, EntityNotFoundError, PathOutsideRootError
from atrox.domain.ports import ToolQuery
from atrox.domain.value_objects import AuditEventType, ExecutionStatus, Language, RiskLevel
from tests.fakes import DEFAULT_NOW, ServiceGraph, content_hash, make_tool


@pytest.fixture
def configured_tool(app: ServiceGraph, tools_root: Path) -> Tool:
    return app.add_tool(
        make_tool(
            tools_root,
            content_hash=content_hash("v1"),
            execution_profile_id=app.profile("host-safe").id,
            risk_level=RiskLevel.MEDIUM,
        )
    )


def _update(tool: Tool, **overrides: Any) -> ToolUpdate:
    base = ToolUpdate(
        name=tool.name,
        description=tool.description,
        category_id=tool.category_id,
        language=tool.language,
        entrypoint=tool.entrypoint,
        version=tool.version,
        risk_level=tool.risk_level,
        notes=tool.notes,
        tags=tuple(tool.tags),
        enabled=tool.enabled,
    )
    return replace(base, **overrides)


def test_search_without_query_returns_all_tools(app: ServiceGraph, tmp_path: Path) -> None:
    app.add_tool(make_tool(tmp_path / "b", name="beta"))
    app.add_tool(make_tool(tmp_path / "a", name="alpha"))

    names = [tool.name for tool in app.catalog.search()]

    assert names == ["alpha", "beta"]


def test_search_filters_by_text_and_flags(app: ServiceGraph, tmp_path: Path) -> None:
    app.add_tool(make_tool(tmp_path / "a", name="nmap-wrapper", favorite=True))
    app.add_tool(make_tool(tmp_path / "b", name="hash-cracker"))

    by_text = app.catalog.search(ToolQuery(text="NMAP"))
    favorites = app.catalog.favorites()

    assert [tool.name for tool in by_text] == ["nmap-wrapper"]
    assert [tool.name for tool in favorites] == ["nmap-wrapper"]


def test_details_include_category_profile_and_recent_executions(app: ServiceGraph, configured_tool: Tool) -> None:
    with app.session.unit_of_work() as uow:
        uow.executions.add(
            ExecutionRecord(
                tool_id=configured_tool.id or 0,
                profile_id=configured_tool.execution_profile_id or 0,
                status=ExecutionStatus.SUCCEEDED,
                started_at=DEFAULT_NOW,
            )
        )
        uow.commit()

    details = app.catalog.details(configured_tool.id or 0)

    assert details.tool == configured_tool
    assert details.profile == app.profile("host-safe")
    assert details.category is None
    assert len(details.recent_executions) == 1


def test_details_of_unknown_tool_raises(app: ServiceGraph) -> None:
    with pytest.raises(EntityNotFoundError):
        app.catalog.details(999)


def test_tags_lists_distinct_tags(app: ServiceGraph, tmp_path: Path) -> None:
    app.add_tool(make_tool(tmp_path / "a", tags=frozenset({"web", "recon"})))
    app.add_tool(make_tool(tmp_path / "b", tags=frozenset({"web"})))

    assert list(app.catalog.tags()) == ["recon", "web"]


def test_register_creates_tool_with_normalized_fields(app: ServiceGraph, tools_root: Path) -> None:
    registration = ManualToolRegistration(
        name="  Coletor  ",
        root_path=tools_root,
        entrypoint=PurePath("bin/run.py"),
        language=Language.PYTHON,
        description="  descrição  ",
        tags=("Web App", " "),
        category_id=app.category("recon").id,
    )

    tool = app.catalog.register(registration)

    assert tool.id is not None
    assert (tool.name, tool.description) == ("Coletor", "descrição")
    assert tool.tags == frozenset({"web-app"})
    assert tool.created_at == tool.updated_at == DEFAULT_NOW
    assert tool.execution_profile_id is None
    assert app.audit_types()[0] is AuditEventType.TOOL_REGISTERED


def test_register_uses_root_returned_by_scanner_validation(app: ServiceGraph, tools_root: Path) -> None:
    app.infra.file_scanner.rejected_roots.add(tools_root)

    with pytest.raises(DomainValidationError):
        app.catalog.register(ManualToolRegistration(name="x", root_path=tools_root))

    assert app.catalog.search() == ()


@pytest.mark.parametrize("entrypoint", ["../escape.py", "bin/../../escape.py"])
def test_register_rejects_entrypoint_outside_root(app: ServiceGraph, tools_root: Path, entrypoint: str) -> None:
    registration = ManualToolRegistration(name="x", root_path=tools_root, entrypoint=PurePath(entrypoint))

    with pytest.raises(PathOutsideRootError):
        app.catalog.register(registration)


def test_register_rejects_entrypoint_symlink_escaping_root(app: ServiceGraph, tools_root: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside.sh"
    outside.write_text("id", encoding="utf-8")
    (tools_root / "run.sh").symlink_to(outside)

    with pytest.raises(PathOutsideRootError):
        app.catalog.register(ManualToolRegistration(name="x", root_path=tools_root, entrypoint=PurePath("run.sh")))


def test_update_with_new_entrypoint_revokes_profile_and_hash(app: ServiceGraph, configured_tool: Tool) -> None:
    updated = app.catalog.update(configured_tool.id or 0, _update(configured_tool, entrypoint=PurePath("other.py")))

    assert updated.entrypoint == PurePath("other.py")
    assert updated.execution_profile_id is None
    assert updated.content_hash is None
    assert app.audit.recent(1)[0].details["entrypoint_changed"] == "true"


def test_update_with_new_entrypoint_clears_approval_time(app: ServiceGraph, tools_root: Path) -> None:
    tool = app.add_tool(make_tool(tools_root))
    app.infra.file_hasher.set(tools_root / "main.py", content_hash("v1"))
    approved = app.catalog.assign_profile(tool.id or 0, app.profile("host-safe").id)

    updated = app.catalog.update(approved.id or 0, _update(approved, entrypoint=PurePath("other.py")))

    assert approved.profile_approved_at == DEFAULT_NOW
    assert (updated.execution_profile_id, updated.profile_approved_at) == (None, None)


def test_update_with_same_entrypoint_keeps_profile_and_hash(app: ServiceGraph, configured_tool: Tool) -> None:
    app.infra.clock.advance(minutes=1)

    updated = app.catalog.update(
        configured_tool.id or 0,
        _update(configured_tool, name="  Renomeada ", version=" 2.0 ", tags=("New",), notes="nota"),
    )

    assert (updated.name, updated.version, updated.notes) == ("Renomeada", "2.0", "nota")
    assert updated.tags == frozenset({"new"})
    assert updated.execution_profile_id == configured_tool.execution_profile_id
    assert updated.content_hash == configured_tool.content_hash
    assert updated.updated_at == DEFAULT_NOW + timedelta(minutes=1)
    assert app.audit.recent(1)[0].details["entrypoint_changed"] == "false"


def test_update_rejects_entrypoint_escaping_root(app: ServiceGraph, configured_tool: Tool) -> None:
    with pytest.raises((PathOutsideRootError, DomainValidationError)):
        app.catalog.update(configured_tool.id or 0, _update(configured_tool, entrypoint=PurePath("../x.py")))

    assert app.stored_tool(configured_tool.id or 0) == configured_tool


def test_update_unknown_tool_raises(app: ServiceGraph, configured_tool: Tool) -> None:
    with pytest.raises(EntityNotFoundError):
        app.catalog.update(999, _update(configured_tool))


def test_set_favorite_persists_flag(app: ServiceGraph, configured_tool: Tool) -> None:
    app.catalog.set_favorite(configured_tool.id or 0, True)

    assert app.stored_tool(configured_tool.id or 0).favorite


def test_assign_profile_persists_and_audits_slug(app: ServiceGraph, tools_root: Path) -> None:
    tool = app.add_tool(make_tool(tools_root))
    profile = app.profile("host-safe")
    pinned = content_hash("reviewed")
    app.infra.file_hasher.set(tools_root / "main.py", pinned)

    stored = app.catalog.assign_profile(tool.id or 0, profile.id)

    event = app.audit.recent(1)[0]
    assert stored.execution_profile_id == profile.id
    assert stored.content_hash == pinned
    assert event.event_type is AuditEventType.PROFILE_CHANGED
    assert event.details["profile"] == "host-safe"


def test_assign_profile_none_clears_and_audits(app: ServiceGraph, configured_tool: Tool) -> None:
    stored = app.catalog.assign_profile(configured_tool.id or 0, None)

    assert stored.execution_profile_id is None
    assert app.audit.recent(1)[0].details["profile"] == "nenhum"


def test_assign_unknown_profile_raises_without_change(app: ServiceGraph, configured_tool: Tool) -> None:
    with pytest.raises(EntityNotFoundError):
        app.catalog.assign_profile(configured_tool.id or 0, 999)

    assert app.stored_tool(configured_tool.id or 0) == configured_tool


def test_remove_deletes_tool_and_audits(app: ServiceGraph, configured_tool: Tool) -> None:
    app.catalog.remove(configured_tool.id or 0)

    assert app.catalog.search() == ()
    assert "removida" in app.audit.recent(1)[0].message


def test_remove_unknown_tool_raises(app: ServiceGraph) -> None:
    with pytest.raises(EntityNotFoundError):
        app.catalog.remove(42)


def test_details_resolve_suggested_profile_without_assigning_it(app: ServiceGraph, tools_root: Path) -> None:
    tool = app.add_tool(make_tool(tools_root, suggested_profile="host-safe"))

    details = app.catalog.details(tool.id or 0)

    assert details.suggested_profile == app.profile("host-safe")
    assert details.profile is None


def test_details_ignore_suggested_profile_that_no_longer_exists(app: ServiceGraph, tools_root: Path) -> None:
    tool = app.add_tool(make_tool(tools_root, suggested_profile="removido"))

    assert app.catalog.details(tool.id or 0).suggested_profile is None

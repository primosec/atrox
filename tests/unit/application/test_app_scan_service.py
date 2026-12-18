from __future__ import annotations

import threading
from dataclasses import replace
from pathlib import Path, PurePath

import pytest

from atrox.application.common import PausableCancellationSource
from atrox.application.dto import ExecutionRequest, ToolUpdate
from atrox.domain.entities import (
    DiscoveredTool,
    ParameterKind,
    PathSkipped,
    ScanEvent,
    ScanFailed,
    ScanProgress,
    ScanWarning,
    SkipReason,
    Tool,
    ToolDiscovered,
    ToolManifest,
    ToolParameter,
)
from atrox.domain.errors import DuplicateEntityError, EntityNotFoundError
from atrox.domain.value_objects import (
    AuditEventType,
    Language,
    OutputFormat,
    RiskLevel,
    SemanticVersion,
    ToolIdentifier,
)
from tests.fakes import DEFAULT_NOW, ServiceGraph, content_hash, make_discovered


@pytest.fixture
def watched(app: ServiceGraph, tools_root: Path) -> Path:
    app.scanner.add_directory(tools_root)
    return tools_root


def _script(app: ServiceGraph, root: Path, *events: ScanEvent) -> None:
    app.infra.file_scanner.script(root, *events)


def _found(discovered: DiscoveredTool) -> ToolDiscovered:
    return ToolDiscovered(discovered)


def _only_tool(app: ServiceGraph) -> Tool:
    tools = app.catalog.search()
    assert len(tools) == 1
    return tools[0]


def test_add_directory_persists_and_audits(app: ServiceGraph, tools_root: Path) -> None:
    directory = app.scanner.add_directory(tools_root)

    assert directory.id is not None
    assert directory.added_at == DEFAULT_NOW
    assert [item.path for item in app.scanner.directories()] == [tools_root]
    assert app.audit_types()[0] is AuditEventType.DIRECTORY_ADDED


def test_add_directory_twice_is_rejected(app: ServiceGraph, watched: Path) -> None:
    with pytest.raises(DuplicateEntityError):
        app.scanner.add_directory(watched)


def test_remove_directory_deletes_and_audits(app: ServiceGraph, watched: Path) -> None:
    directory_id = app.scanner.directories()[0].id or 0

    app.scanner.remove_directory(directory_id)

    assert app.scanner.directories() == ()
    assert app.audit_types()[0] is AuditEventType.DIRECTORY_REMOVED


def test_remove_unknown_directory_raises(app: ServiceGraph) -> None:
    with pytest.raises(EntityNotFoundError):
        app.scanner.remove_directory(77)


def test_scan_creates_tool_with_category_from_hint(app: ServiceGraph, watched: Path) -> None:
    digest = content_hash("tool")
    _script(app, watched, _found(make_discovered(watched / "recon" / "sub", category_hint="recon", digest=digest)))

    report = app.scanner.scan(PausableCancellationSource())

    tool = _only_tool(app)
    assert (report.discovered, report.created, report.updated) == (1, 1, 0)
    assert tool.category_id == app.category("recon").id
    assert tool.risk_level is RiskLevel.MEDIUM
    assert tool.content_hash == digest
    assert tool.source_path == watched / "recon" / "sub"
    assert tool.last_scanned_at == DEFAULT_NOW
    assert tool.execution_profile_id is None


def test_scan_prefers_manifest_category_over_hint(app: ServiceGraph, watched: Path) -> None:
    manifest = ToolManifest(category="Malware")
    _script(app, watched, _found(make_discovered(watched / "x", category_hint="scripts", manifest=manifest)))

    app.scanner.scan(PausableCancellationSource())

    tool = _only_tool(app)
    assert tool.category_id == app.category("malware").id
    assert tool.risk_level is RiskLevel.CRITICAL


@pytest.mark.parametrize("hint", [None, "desconhecida"])
def test_scan_falls_back_to_uncategorized(app: ServiceGraph, watched: Path, hint: str | None) -> None:
    _script(app, watched, _found(make_discovered(watched / "x", category_hint=hint)))

    app.scanner.scan(PausableCancellationSource())

    assert _only_tool(app).category_id == app.category("uncategorized").id


def test_scan_uses_manifest_metadata_but_never_assigns_profile(app: ServiceGraph, watched: Path) -> None:
    manifest = ToolManifest(
        name="Ferramenta Declarada",
        description="descrita no manifesto",
        version="1.2.3",
        tags=("Web", "bad/tag", "lab"),
        profile="host-safe",
    )
    _script(app, watched, _found(make_discovered(watched / "x", manifest=manifest)))

    app.scanner.scan(PausableCancellationSource())

    tool = _only_tool(app)
    assert (tool.name, tool.description, tool.version) == ("Ferramenta Declarada", "descrita no manifesto", "1.2.3")
    assert tool.tags == frozenset({"web", "lab"})
    assert tool.execution_profile_id is None


def test_scan_truncates_overlong_manifest_name(app: ServiceGraph, watched: Path) -> None:
    _script(app, watched, _found(make_discovered(watched / "x", manifest=ToolManifest(name="n" * 500))))

    app.scanner.scan(PausableCancellationSource())

    assert len(_only_tool(app).name) == 200


def test_scan_survives_manifest_with_blank_name(app: ServiceGraph, watched: Path) -> None:
    _script(
        app,
        watched,
        _found(make_discovered(watched / "bad", manifest=ToolManifest(name="   "))),
        _found(make_discovered(watched / "good")),
    )

    report = app.scanner.scan(PausableCancellationSource())

    assert report.created >= 1


def test_scan_records_audit_for_each_new_tool(app: ServiceGraph, watched: Path) -> None:
    _script(app, watched, _found(make_discovered(watched / "a")), _found(make_discovered(watched / "b")))

    app.scanner.scan(PausableCancellationSource())

    types = app.audit_types()
    assert types.count(AuditEventType.TOOL_REGISTERED) == 2
    assert types[0] is AuditEventType.SCAN_COMPLETED


def test_rescan_updates_existing_tool_by_source_path(app: ServiceGraph, watched: Path) -> None:
    discovered = make_discovered(watched / "x", digest=content_hash("v1"))
    _script(app, watched, _found(discovered))
    app.scanner.scan(PausableCancellationSource())
    app.infra.clock.advance(hours=1)

    report = app.scanner.scan(PausableCancellationSource())

    tool = _only_tool(app)
    assert (report.created, report.updated, report.content_changed) == (0, 1, 0)
    assert tool.last_scanned_at == DEFAULT_NOW.replace(hour=13)


def test_rescan_never_lowers_risk_level(app: ServiceGraph, watched: Path) -> None:
    _script(app, watched, _found(make_discovered(watched / "x", category_hint="malware")))
    app.scanner.scan(PausableCancellationSource())
    app.infra.file_scanner.events[watched] = [_found(make_discovered(watched / "x", category_hint="scripts"))]

    app.scanner.scan(PausableCancellationSource())

    assert _only_tool(app).risk_level is RiskLevel.CRITICAL


def _review(app: ServiceGraph, tool: Tool, entrypoint: Path, label: str) -> None:
    app.infra.file_hasher.set(entrypoint, content_hash(label))
    app.catalog.assign_profile(tool.id or 0, app.profile("host-safe").id)


def test_rescan_with_same_hash_keeps_profile(app: ServiceGraph, watched: Path) -> None:
    _script(app, watched, _found(make_discovered(watched / "x", digest=content_hash("v1"))))
    app.scanner.scan(PausableCancellationSource())
    tool = _only_tool(app)
    _review(app, tool, watched / "x" / "main.py", "v1")

    app.scanner.scan(PausableCancellationSource())

    assert _only_tool(app).execution_profile_id == app.profile("host-safe").id
    assert _only_tool(app).profile_approved_at is not None


def test_rescan_with_changed_hash_revokes_profile_and_audits(app: ServiceGraph, watched: Path) -> None:
    _script(app, watched, _found(make_discovered(watched / "x", digest=content_hash("v1"))))
    app.scanner.scan(PausableCancellationSource())
    tool = _only_tool(app)
    _review(app, tool, watched / "x" / "main.py", "v1")
    app.infra.file_scanner.events[watched] = [_found(make_discovered(watched / "x", digest=content_hash("v2")))]

    report = app.scanner.scan(PausableCancellationSource())

    updated = _only_tool(app)
    changed = [event for event in app.audit.recent(50) if event.event_type is AuditEventType.TOOL_CONTENT_CHANGED]
    assert report.content_changed == 1
    assert updated.execution_profile_id is None
    assert updated.profile_approved_at is None
    assert updated.content_hash == content_hash("v2")
    assert changed[0].details == {"tool_id": str(tool.id), "profile_revoked": "true"}


def test_rescan_preserves_user_edited_entrypoint(app: ServiceGraph, watched: Path) -> None:
    _script(app, watched, _found(make_discovered(watched / "x", entrypoint="main.py")))
    app.scanner.scan(PausableCancellationSource())
    tool = _only_tool(app)
    app.catalog.update(tool.id or 0, ToolUpdate(name=tool.name, language=tool.language, entrypoint=PurePath("cli.py")))

    app.scanner.scan(PausableCancellationSource())

    assert _only_tool(app).entrypoint == PurePath("cli.py")


def test_rescan_does_not_pin_hash_of_a_different_entrypoint(app: ServiceGraph, watched: Path) -> None:
    source = watched / "x"
    _script(app, watched, _found(make_discovered(source, entrypoint="main.py", digest=content_hash("main"))))
    app.scanner.scan(PausableCancellationSource())
    tool = _only_tool(app)
    app.catalog.update(tool.id or 0, ToolUpdate(name=tool.name, language=tool.language, entrypoint=PurePath("cli.py")))
    app.scanner.scan(PausableCancellationSource())
    app.infra.file_hasher.set(source / "main.py", content_hash("main"))
    _review(app, tool, source / "cli.py", "cli")

    plan = app.executions.plan(ExecutionRequest(tool_id=tool.id or 0))

    assert plan.can_execute, plan.blockers


def test_scan_counts_skipped_paths_failures_and_ignores_progress(app: ServiceGraph, watched: Path) -> None:
    failure = ScanFailed(watched / "locked", "permissão negada")
    _script(
        app,
        watched,
        PathSkipped(watched / "link", SkipReason.SYMLINK),
        PathSkipped(watched / ".git", SkipReason.IGNORED),
        ScanProgress(directories_visited=3, files_seen=10),
        failure,
    )

    report = app.scanner.scan(PausableCancellationSource())

    assert report.skipped == 2
    assert report.failures == (failure,)
    assert report.discovered == 0
    assert app.audit.recent(1)[0].details["failures"] == "1"


def test_scan_notifies_listener_for_every_event(app: ServiceGraph, watched: Path) -> None:
    events: list[ScanEvent] = [_found(make_discovered(watched / "a")), ScanProgress(1, 1)]
    _script(app, watched, *events)
    received: list[ScanEvent] = []

    app.scanner.scan(PausableCancellationSource(), received.append)

    assert received == events


def test_scan_passes_options_from_settings(app: ServiceGraph, watched: Path) -> None:
    store = app.infra.settings_store
    store.save(replace(store.load(), scanner=replace(store.load().scanner, max_depth=3, follow_symlinks=True)))

    app.scanner.scan(PausableCancellationSource())

    _, options = app.infra.file_scanner.scanned[0]
    assert options.max_depth == 3
    assert options.follow_symlinks


def test_scan_visits_every_enabled_directory(app: ServiceGraph, tmp_path: Path) -> None:
    first, second = tmp_path / "one", tmp_path / "two"
    app.scanner.add_directory(first)
    app.scanner.add_directory(second)
    _script(app, first, _found(make_discovered(first / "a")))
    _script(app, second, _found(make_discovered(second / "b")))

    report = app.scanner.scan(PausableCancellationSource())

    assert report.directories == 2
    assert report.created == 2


def test_scan_without_directories_produces_empty_report(app: ServiceGraph) -> None:
    report = app.scanner.scan(PausableCancellationSource())

    assert (report.directories, report.discovered, report.cancelled) == (0, 0, False)
    assert report.started_at == report.finished_at == DEFAULT_NOW


def test_cancel_before_scan_processes_nothing(app: ServiceGraph, watched: Path) -> None:
    _script(app, watched, _found(make_discovered(watched / "a")))
    control = PausableCancellationSource()
    control.cancel()

    report = app.scanner.scan(control)

    assert report.cancelled
    assert report.created == 0
    assert app.infra.file_scanner.scanned == []
    assert app.audit.recent(1)[0].message == "Varredura cancelada"


def test_cancel_during_scan_stops_and_keeps_processed_tools(app: ServiceGraph, watched: Path) -> None:
    _script(
        app,
        watched,
        _found(make_discovered(watched / "a")),
        _found(make_discovered(watched / "b")),
        _found(make_discovered(watched / "c")),
    )
    control = PausableCancellationSource()

    report = app.scanner.scan(control, lambda _event: control.cancel())

    assert report.cancelled
    assert report.created == 1
    assert [tool.name for tool in app.catalog.search()] == ["a"]


def test_paused_scan_waits_until_resumed(app: ServiceGraph, watched: Path) -> None:
    _script(app, watched, _found(make_discovered(watched / "a")), _found(make_discovered(watched / "b")))
    control = PausableCancellationSource()
    control.pause()
    resumer = threading.Timer(0.05, control.resume)
    resumer.start()

    report = app.scanner.scan(control)
    resumer.join()

    assert not control.paused
    assert report.created == 2
    assert not report.cancelled


def test_cancel_while_paused_unblocks_and_stops(app: ServiceGraph, watched: Path) -> None:
    _script(app, watched, _found(make_discovered(watched / "a")))
    control = PausableCancellationSource()
    control.pause()
    canceller = threading.Timer(0.05, control.cancel)
    canceller.start()

    report = app.scanner.scan(control)
    canceller.join()

    assert report.cancelled
    assert report.created == 0


def test_scan_binary_tool_gets_high_risk(app: ServiceGraph, watched: Path) -> None:
    discovered = make_discovered(watched / "bin", language=Language.BINARY, is_binary=True, category_hint="scripts")
    _script(app, watched, _found(discovered))

    app.scanner.scan(PausableCancellationSource())

    assert _only_tool(app).risk_level is RiskLevel.HIGH


def test_scan_persists_manifest_v1_fields(app: ServiceGraph, watched: Path) -> None:
    manifest = ToolManifest(
        tool_id="forensics.hash_identifier",
        category="forensics",
        profile="host-safe",
        minimum_atrox_version="0.1.0",
    )
    _script(app, watched, _found(make_discovered(watched / "Forensics" / "hash_identifier", manifest=manifest)))

    report = app.scanner.scan(PausableCancellationSource())

    tool = _only_tool(app)
    assert tool.manifest_id == ToolIdentifier("forensics.hash_identifier")
    assert tool.suggested_profile == "host-safe"
    assert tool.minimum_atrox_version == SemanticVersion(0, 1, 0)
    assert tool.execution_profile_id is None
    assert report.warnings == ()


def test_scan_reports_manifest_warnings_and_notifies_listener(app: ServiceGraph, watched: Path) -> None:
    source = watched / "Scripts" / "malware" / "hash_identifier"
    manifest = ToolManifest(
        category="malware-research", warnings=("Seção [atrox] desconhecida no manifesto; ignorada",)
    )
    _script(app, watched, _found(make_discovered(source, category_hint="scripts", manifest=manifest)))
    seen: list[ScanEvent] = []

    report = app.scanner.scan(PausableCancellationSource(), seen.append)

    assert [warning.message for warning in report.warnings] == [
        "Seção [atrox] desconhecida no manifesto; ignorada",
        "Categoria 'malware-research' do manifesto interpretada como malware",
    ]
    assert all(warning.path == source for warning in report.warnings)
    assert [event for event in seen if isinstance(event, ScanWarning)] == list(report.warnings)
    assert _only_tool(app).risk_level is RiskLevel.CRITICAL


def test_scan_warns_when_suggested_host_profile_conflicts_with_critical_risk(app: ServiceGraph, watched: Path) -> None:
    manifest = ToolManifest(category="malware", profile="host-safe")
    _script(app, watched, _found(make_discovered(watched / "x", manifest=manifest)))

    report = app.scanner.scan(PausableCancellationSource())

    assert len(report.warnings) == 1
    assert "incompatível com risco crítico" in report.warnings[0].message


def test_scan_never_reassigns_identifier_owned_by_another_tool(app: ServiceGraph, watched: Path) -> None:
    manifest = ToolManifest(tool_id="recon.scanner", category="recon")
    _script(
        app,
        watched,
        _found(make_discovered(watched / "first", manifest=manifest)),
        _found(make_discovered(watched / "second", manifest=manifest)),
    )

    report = app.scanner.scan(PausableCancellationSource())

    first, second = sorted(app.catalog.search(), key=lambda tool: tool.id or 0)
    assert first.manifest_id == ToolIdentifier("recon.scanner")
    assert second.manifest_id is None
    assert [warning.path for warning in report.warnings] == [watched / "second"]
    assert "já pertence à ferramenta first" in report.warnings[0].message


def test_rescan_keeps_own_identifier_and_refreshes_manifest_fields(app: ServiceGraph, watched: Path) -> None:
    source = watched / "x"
    first = ToolManifest(tool_id="recon.x", category="recon", profile="host-safe", minimum_atrox_version="0.1.0")
    _script(app, watched, _found(make_discovered(source, manifest=first)))
    app.scanner.scan(PausableCancellationSource())
    app.infra.file_scanner.events[watched] = [_found(make_discovered(source, manifest=ToolManifest(tool_id="recon.x")))]

    report = app.scanner.scan(PausableCancellationSource())

    tool = _only_tool(app)
    assert tool.manifest_id == ToolIdentifier("recon.x")
    assert tool.suggested_profile == ""
    assert tool.minimum_atrox_version is None
    assert report.warnings == ()


def test_rescan_clears_manifest_fields_when_manifest_disappears(app: ServiceGraph, watched: Path) -> None:
    source = watched / "x"
    _script(app, watched, _found(make_discovered(source, manifest=ToolManifest(tool_id="recon.x", profile="vm-lab"))))
    app.scanner.scan(PausableCancellationSource())
    app.infra.file_scanner.events[watched] = [_found(make_discovered(source))]

    app.scanner.scan(PausableCancellationSource())

    tool = _only_tool(app)
    assert (tool.manifest_id, tool.suggested_profile) == (None, "")


def test_scan_persists_and_refreshes_manifest_parameters(app: ServiceGraph, watched: Path) -> None:
    source = watched / "x"
    parameter = ToolParameter("file", ParameterKind.FILE, flag="--file", required=True)
    _script(app, watched, _found(make_discovered(source, manifest=ToolManifest(parameters=(parameter,)))))
    app.scanner.scan(PausableCancellationSource())
    assert _only_tool(app).parameters == (parameter,)
    app.infra.file_scanner.events[watched] = [_found(make_discovered(source, manifest=ToolManifest()))]

    app.scanner.scan(PausableCancellationSource())

    assert _only_tool(app).parameters == ()


def test_scan_records_and_refreshes_declared_output_format(app: ServiceGraph, watched: Path) -> None:
    declared = make_discovered(watched / "x", manifest=ToolManifest(name="x", output_format="json"))
    _script(app, watched, _found(declared))
    app.scanner.scan(PausableCancellationSource())
    assert _only_tool(app).output_format is OutputFormat.JSON

    app.infra.file_scanner.events[watched] = [_found(make_discovered(watched / "x", manifest=ToolManifest(name="x")))]
    app.scanner.scan(PausableCancellationSource())

    assert _only_tool(app).output_format is None

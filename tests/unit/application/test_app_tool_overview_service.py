from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest

from atrox.application.services.tool_overview_service import (
    LAST_OUTPUT_LINES,
    MAX_OUTPUT_LINE_LENGTH,
    fit_line,
    strip_terminal_controls,
)
from atrox.domain.entities import ExecutionRecord, Tool
from atrox.domain.errors import EntityNotFoundError
from atrox.domain.services import REDACTED
from atrox.domain.value_objects import (
    ContentHash,
    ExecutionStatus,
    IntegrityStatus,
    SemanticVersion,
    ToolState,
)
from tests.fakes import DEFAULT_NOW, ServiceGraph, content_hash, make_tool

REVIEWED_HASH = content_hash("v1")


def _entry(tool: Tool) -> Path:
    entry = tool.entrypoint_path
    assert entry is not None
    return entry


def _present(app: ServiceGraph, tool: Tool, digest: ContentHash = REVIEWED_HASH) -> None:
    entry = _entry(tool)
    app.infra.path_inspector.files.add(entry)
    app.infra.file_hasher.set(entry, digest)


def _approved(app: ServiceGraph, tools_root: Path, tool: Tool | None = None) -> Tool:
    stored = app.add_tool(tool or make_tool(tools_root, content_hash=REVIEWED_HASH))
    _present(app, stored)
    return app.catalog.assign_profile(stored.id or 0, app.profile("host-safe").id)


def _record(app: ServiceGraph, tool: Tool, log: Path | None, *, minutes: int = 0) -> ExecutionRecord:
    started = DEFAULT_NOW + timedelta(minutes=minutes)
    with app.session.unit_of_work() as uow:
        stored = uow.executions.add(
            ExecutionRecord(
                tool_id=tool.id or 0,
                profile_id=app.profile("host-safe").id or 0,
                status=ExecutionStatus.SUCCEEDED,
                started_at=started,
                finished_at=started + timedelta(seconds=2),
                exit_code=0,
                log_path=log,
            )
        )
        uow.commit()
    return stored


def test_assign_profile_records_approval_time(app: ServiceGraph, tools_root: Path) -> None:
    approved = _approved(app, tools_root)

    assert approved.profile_approved_at == DEFAULT_NOW
    assert app.stored_tool(approved.id or 0).profile_approved_at == DEFAULT_NOW


def test_removing_profile_clears_approval_time(app: ServiceGraph, tools_root: Path) -> None:
    approved = _approved(app, tools_root)

    revoked = app.catalog.assign_profile(approved.id or 0, None)

    assert (revoked.execution_profile_id, revoked.profile_approved_at) == (None, None)


def test_reviewed_tool_with_matching_hash_is_reviewed(app: ServiceGraph, tools_root: Path) -> None:
    approved = _approved(app, tools_root)

    overview = app.tool_overview.overview(approved.id or 0)

    assert overview.state is ToolState.REVIEWED
    assert overview.integrity is IntegrityStatus.VERIFIED
    assert overview.current_hash == REVIEWED_HASH
    assert overview.details.profile == app.profile("host-safe")
    assert overview.last_execution is None
    assert overview.last_output == ()


def test_entrypoint_changed_on_disk_is_reported_before_rescan(app: ServiceGraph, tools_root: Path) -> None:
    approved = _approved(app, tools_root)
    _present(app, approved, content_hash("v2"))

    overview = app.tool_overview.overview(approved.id or 0)

    assert overview.integrity is IntegrityStatus.CHANGED
    assert overview.state is ToolState.CHANGED
    assert overview.current_hash == content_hash("v2")


def test_missing_entrypoint_makes_tool_unavailable(app: ServiceGraph, tools_root: Path) -> None:
    tool = app.add_tool(make_tool(tools_root, content_hash=REVIEWED_HASH))

    overview = app.tool_overview.overview(tool.id or 0)

    assert overview.integrity is IntegrityStatus.MISSING
    assert overview.state is ToolState.UNAVAILABLE
    assert app.infra.file_hasher.calls == []


def test_unreviewed_tool_with_suggestion_awaits_approval(app: ServiceGraph, tools_root: Path) -> None:
    tool = app.add_tool(make_tool(tools_root, content_hash=REVIEWED_HASH, suggested_profile="host-safe"))
    _present(app, tool)

    overview = app.tool_overview.overview(tool.id or 0)

    assert overview.state is ToolState.PENDING_REVIEW
    assert overview.integrity is IntegrityStatus.NOT_REVIEWED
    assert overview.awaits_approval


def test_reviewed_tool_requiring_newer_atrox_is_incompatible(app: ServiceGraph, tools_root: Path) -> None:
    tool = make_tool(tools_root, content_hash=REVIEWED_HASH, minimum_atrox_version=SemanticVersion(9, 0, 0))
    approved = _approved(app, tools_root, tool)

    assert app.tool_overview.overview(approved.id or 0).state is ToolState.INCOMPATIBLE


def test_last_execution_output_is_redacted_sanitized_and_bounded(app: ServiceGraph, tools_root: Path) -> None:
    approved = _approved(app, tools_root)
    older = Path("/fake/data/logs/executions/older.log")
    latest = Path("/fake/data/logs/executions/latest.log")
    _record(app, approved, older, minutes=0)
    record = _record(app, approved, latest, minutes=5)
    noise = "".join(f"[stdout] linha {index}\n" for index in range(40))
    app.infra.execution_logs.contents[latest] = noise + "[stderr] \x1b[31mtoken=abc123\x1b[0m\x07 fim\n"

    overview = app.tool_overview.overview(approved.id or 0)

    assert overview.last_execution == record
    assert len(overview.last_output) == LAST_OUTPUT_LINES
    assert overview.last_output[-1] == f"[stderr] token={REDACTED} fim"
    assert overview.last_output[0] == "[stdout] linha 21"


def test_last_execution_without_readable_log_has_no_output(app: ServiceGraph, tools_root: Path) -> None:
    approved = _approved(app, tools_root)
    _record(app, approved, Path("/fake/data/logs/executions/removed.log"))

    assert app.tool_overview.overview(approved.id or 0).last_output == ()


def test_unknown_tool_is_not_found(app: ServiceGraph) -> None:
    with pytest.raises(EntityNotFoundError):
        app.tool_overview.overview(999)


def test_fit_line_truncates_long_lines_and_expands_tabs() -> None:
    assert fit_line("a\tb") == "a   b"
    assert len(fit_line("x" * 1_000)) == MAX_OUTPUT_LINE_LENGTH
    assert fit_line("x" * 1_000).endswith("...")


def test_strip_terminal_controls_keeps_line_breaks_and_drops_escapes() -> None:
    assert strip_terminal_controls("\x1b]0;titulo\x07ok\r\n\x1b[1mfim\x1b[0m") == "ok\nfim"

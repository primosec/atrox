from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from atrox.application.dto import ExecutionRequest
from atrox.domain.entities import ExecutionRecord, ResultField, Tool
from atrox.domain.value_objects import ExecutionStatus, OutputFormat, ResultStatus
from atrox.presentation.gui.pages.terminal.session_view import ExecutionSessionView
from atrox.presentation.gui.pages.tools.catalog_view import ToolCatalogView
from atrox.presentation.gui.presenters.execution_plan import describe_plan
from atrox.presentation.gui.presenters.execution_result import (
    TRUNCATED_NOTICE,
    result_channel_text,
    result_rows,
    result_summary,
)
from atrox.presentation.gui.theme import Level
from tests.fakes import content_hash, make_tool
from tests.unit.presentation.gui.gui_support import GuiHarness

pytestmark = pytest.mark.gui

STARTED = datetime(2026, 12, 17, 10, 0, tzinfo=UTC)


def _record(status: ResultStatus, *fields: ResultField, truncated: bool = False) -> ExecutionRecord:
    return ExecutionRecord(
        tool_id=1,
        profile_id=1,
        status=ExecutionStatus.SUCCEEDED,
        started_at=STARTED,
        result_status=status,
        result_fields=fields,
        result_truncated=truncated,
    )


def _ready_tool(harness: GuiHarness, root: Path, *, declared: bool) -> Tool:
    graph = harness.graph
    pinned = content_hash("revisado")
    graph.infra.file_hasher.set(root / "main.py", pinned)
    graph.infra.path_inspector.files.add(root / "main.py")
    return graph.add_tool(
        make_tool(
            root,
            name="Hash Identifier",
            content_hash=pinned,
            execution_profile_id=graph.profile("host-safe").id,
            output_format=OutputFormat.JSON if declared else None,
        )
    )


def _run(harness: GuiHarness, tool: Tool) -> ExecutionSessionView:
    plan = harness.graph.executions.plan(ExecutionRequest(tool_id=tool.id or 0))
    view = ExecutionSessionView(harness.context, plan)
    view.start()
    harness.settle()
    return view


def test_summary_levels_follow_result_status() -> None:
    captured = _record(ResultStatus.CAPTURED, ResultField("SHA-256", "abc"))
    truncated = _record(ResultStatus.CAPTURED, ResultField("a", "b"), truncated=True)

    assert result_summary(captured)[1] is Level.SUCCESS
    assert TRUNCATED_NOTICE in result_summary(truncated)[0]
    assert result_summary(truncated)[1] is Level.WARNING
    assert result_summary(_record(ResultStatus.EMPTY))[1] is Level.WARNING
    assert result_summary(_record(ResultStatus.TOO_LARGE))[1] is Level.CRITICAL
    assert [(row.label, row.value) for row in result_rows(captured)] == [("SHA-256", "abc")]


def test_plan_shows_structured_output_channel(harness: GuiHarness, tmp_path: Path) -> None:
    tool = _ready_tool(harness, tmp_path, declared=True)
    plan = harness.graph.executions.plan(ExecutionRequest(tool_id=tool.id or 0))

    rows = {row.label: row.value for row in describe_plan(plan)}

    assert rows["Resultado estruturado"] == result_channel_text(True)
    assert "ATROX_RESULT_FILE" in rows["Resultado estruturado"]


def test_session_shows_captured_result_after_execution(harness: GuiHarness, tmp_path: Path) -> None:
    tool = _ready_tool(harness, tmp_path, declared=True)
    harness.graph.infra.result_files.next_content = '{"SHA-256": "e3b0c442", "Comparação": "confere"}'.encode()

    view = _run(harness, tool)

    assert view.record is not None
    assert view.result_visible
    assert view.result_view.field_values() == {"SHA-256": "e3b0c442", "Comparação": "confere"}
    assert view.result_view.summary_text().startswith("Resultado capturado")


def test_session_hides_result_when_tool_does_not_declare_output(harness: GuiHarness, tmp_path: Path) -> None:
    view = _run(harness, _ready_tool(harness, tmp_path, declared=False))

    assert view.record is not None
    assert not view.result_visible


def test_tool_page_shows_result_of_last_execution(harness: GuiHarness, tmp_path: Path) -> None:
    tool = _ready_tool(harness, tmp_path, declared=True)
    harness.graph.infra.result_files.next_content = b'{"SHA-256": "e3b0c442"}'
    _run(harness, tool)
    catalog = ToolCatalogView(harness.context)
    catalog.refresh()
    harness.settle()

    catalog.open_tool(tool.id or 0)
    harness.settle()

    assert catalog.page.result_visible
    assert catalog.page.result_view.field_values() == {"SHA-256": "e3b0c442"}


def test_tool_page_explains_missing_execution(harness: GuiHarness, tmp_path: Path) -> None:
    tool = _ready_tool(harness, tmp_path, declared=True)
    catalog = ToolCatalogView(harness.context)
    catalog.refresh()
    harness.settle()

    catalog.open_tool(tool.id or 0)
    harness.settle()

    assert catalog.page.result_visible
    assert catalog.page.result_view.summary_text() == "Nenhuma execução registrada."


def test_tool_page_hides_result_for_tools_without_output(harness: GuiHarness, tmp_path: Path) -> None:
    tool = _ready_tool(harness, tmp_path, declared=False)
    catalog = ToolCatalogView(harness.context)
    catalog.refresh()
    harness.settle()

    catalog.open_tool(tool.id or 0)
    harness.settle()

    assert not catalog.page.result_visible

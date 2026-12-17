from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from atrox.application.dto import ExecutionPlan, ExecutionRequest
from atrox.domain.ports import CommandSpec
from atrox.domain.services import DEFAULT_EXECUTION_PROFILES
from atrox.presentation.gui.dialogs.execution_review import ExecutionReviewDialog
from tests.fakes import make_tool
from tests.unit.presentation.gui.gui_support import GuiHarness

pytestmark = pytest.mark.gui

HOST_PROFILE = replace(next(p for p in DEFAULT_EXECUTION_PROFILES if p.slug == "host-safe"), id=2)


def _plan(tmp_path: Path, *, blockers: tuple[str, ...] = ()) -> ExecutionPlan:
    tool = make_tool(tmp_path, id=7)
    command = CommandSpec(
        executable=Path("/usr/bin/python3"),
        arguments=(str(tmp_path / "main.py"), "--alvo", "10.0.0.5"),
        working_directory=tmp_path,
        environment={"PATH": "/usr/bin"},
        timeout_seconds=300,
        max_output_bytes=1_048_576,
    )
    return ExecutionPlan(
        request=ExecutionRequest(tool_id=7, arguments=("--alvo", "10.0.0.5")),
        tool=tool,
        profile=HOST_PROFILE,
        command=None if blockers else command,
        blockers=blockers,
        network_policy="Sem restrição",
        mounted_paths=(tmp_path,),
        display_arguments=("--alvo", "10.0.0.5"),
    )


def _dialog(harness: GuiHarness, tmp_path: Path) -> ExecutionReviewDialog:
    return ExecutionReviewDialog(harness.context, make_tool(tmp_path, id=7))


def test_execute_is_disabled_while_blockers_exist(harness: GuiHarness, tmp_path: Path) -> None:
    dialog = _dialog(harness, tmp_path)

    dialog.show_plan(_plan(tmp_path, blockers=("Nenhum perfil de execução associado",)))
    dialog.confirmation.setChecked(True)

    assert not dialog.confirmation.isEnabled()
    assert not dialog.execute_button.isEnabled()
    assert dialog.approved_plan is None


def test_execute_requires_explicit_confirmation(harness: GuiHarness, tmp_path: Path) -> None:
    dialog = _dialog(harness, tmp_path)
    plan = _plan(tmp_path)

    dialog.show_plan(plan)
    assert not dialog.execute_button.isEnabled()

    dialog.confirmation.setChecked(True)
    assert dialog.execute_button.isEnabled()
    assert dialog.approved_plan is plan


def test_editing_arguments_invalidates_the_reviewed_plan(harness: GuiHarness, tmp_path: Path) -> None:
    dialog = _dialog(harness, tmp_path)
    dialog.show_plan(_plan(tmp_path))
    dialog.confirmation.setChecked(True)

    dialog.arguments_input.setText("--alvo 192.168.0.1")

    assert not dialog.execute_button.isEnabled()
    assert dialog.approved_plan is None


def test_plan_requested_from_service_reports_missing_profile(harness: GuiHarness, tmp_path: Path) -> None:
    tool = harness.graph.add_tool(make_tool(tmp_path))
    dialog = ExecutionReviewDialog(harness.context, tool)

    dialog.request_plan()
    harness.settle()

    assert harness.errors.errors == []
    assert not dialog.execute_button.isEnabled()
    assert dialog.approved_plan is None

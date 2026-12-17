from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtWidgets import QLineEdit

from atrox.application.dto import ExecutionPlan, ExecutionRequest
from atrox.domain.entities import ParameterKind, ToolParameter
from atrox.domain.ports import CommandSpec
from atrox.domain.services import DEFAULT_EXECUTION_PROFILES
from atrox.domain.value_objects import RiskLevel
from atrox.presentation.gui.dialogs.execution_review import ExecutionReviewDialog
from tests.fakes import content_hash, make_tool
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


def test_editing_parameters_invalidates_the_reviewed_plan(harness: GuiHarness, tmp_path: Path) -> None:
    parameter = ToolParameter("target", ParameterKind.TEXT, flag="--target")
    dialog = ExecutionReviewDialog(harness.context, make_tool(tmp_path, id=7, parameters=(parameter,)))
    dialog.show_plan(_plan(tmp_path))
    dialog.confirmation.setChecked(True)
    assert dialog.execute_button.isEnabled()

    target = dialog.parameter_form.input_for("target")
    assert isinstance(target, QLineEdit)
    target.setText("10.0.0.5")

    assert not dialog.execute_button.isEnabled()
    assert dialog.approved_plan is None


def test_plan_request_sends_parameter_values(harness: GuiHarness, tmp_path: Path) -> None:
    sample = tmp_path / "amostra.bin"
    harness.graph.infra.path_inspector.files.add(sample)
    parameter = ToolParameter("file", ParameterKind.FILE, label="Arquivo", flag="--file", required=True)
    pinned = content_hash("revisado")
    harness.graph.infra.file_hasher.set(tmp_path / "hash" / "main.py", pinned)
    tool = harness.graph.add_tool(
        make_tool(
            tmp_path / "hash",
            parameters=(parameter,),
            content_hash=pinned,
            risk_level=RiskLevel.LOW,
            execution_profile_id=harness.graph.profile("host-safe").id,
        )
    )
    dialog = ExecutionReviewDialog(harness.context, tool)
    file_input = dialog.parameter_form.input_for("file")
    assert isinstance(file_input, QLineEdit)
    file_input.setText(str(sample))

    dialog.request_plan()
    harness.settle()
    dialog.confirmation.setChecked(True)

    plan = dialog.approved_plan
    assert plan is not None
    assert plan.request.parameter_values == (("file", str(sample)),)
    assert plan.display_arguments == (f"--file={sample}",)

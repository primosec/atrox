from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QCheckBox, QComboBox, QLineEdit

from atrox.application.dto import ToolOverview
from atrox.domain.entities import ParameterKind, Tool, ToolParameter
from atrox.domain.value_objects import IntegrityStatus, ToolState
from atrox.presentation.gui.dialogs.execution_review import ExecutionReviewDialog
from atrox.presentation.gui.dialogs.parameter_form import ParameterForm, ParameterValues
from atrox.presentation.gui.pages.tools.catalog_view import ToolCatalogView
from atrox.presentation.gui.pages.tools.tool_actions import ToolActions
from atrox.presentation.gui.presenters.tool_page import (
    UNKNOWN_APPROVAL_DATE,
    approved_profile_text,
    breadcrumb,
    integrity_text,
    next_step,
    output_text,
    overview_rows,
    suggestion_text,
)
from atrox.presentation.gui.theme import Level
from tests.fakes import DEFAULT_NOW, content_hash, make_tool
from tests.unit.presentation.gui.gui_support import GuiHarness

pytestmark = pytest.mark.gui

PARAMETERS = (
    ToolParameter("file", ParameterKind.FILE, label="Arquivo para analisar", flag="--file", required=True),
    ToolParameter("algorithm", ParameterKind.CHOICE, flag="--algorithm", choices=("md5", "sha256"), default="sha256"),
    ToolParameter("uppercase", ParameterKind.FLAG, flag="--uppercase"),
)


def _stored(harness: GuiHarness, root: Path, **overrides: object) -> Tool:
    tool = harness.graph.add_tool(make_tool(root, name="Hash Identifier", **overrides))
    entry = root / "main.py"
    harness.graph.infra.path_inspector.files.add(entry)
    harness.graph.infra.file_hasher.set(entry, content_hash("v1"))
    return tool


def _approve(harness: GuiHarness, tool: Tool) -> Tool:
    return harness.graph.catalog.assign_profile(tool.id or 0, harness.graph.profile("host-safe").id)


def _overview(harness: GuiHarness, tool: Tool) -> ToolOverview:
    return harness.graph.tool_overview.overview(tool.id or 0)


def _catalog(harness: GuiHarness) -> ToolCatalogView:
    view = ToolCatalogView(harness.context)
    view.refresh()
    harness.settle()
    return view


def test_presenter_describes_reviewed_tool(harness: GuiHarness, tmp_path: Path) -> None:
    overview = _overview(harness, _approve(harness, _stored(harness, tmp_path)))
    rows = {row.label: row for row in overview_rows(overview)}

    assert breadcrumb(overview) == "ATROX / Ferramentas / Hash Identifier"
    assert rows["Estado"].value == "Revisada"
    assert rows["Estado"].level is Level.SUCCESS
    assert integrity_text(overview) == f"Hash revisado confere (sha256:{content_hash('v1').short}...)"
    assert "(host-safe), aprovado em" in rows["Perfil"].value
    assert next_step(overview)[1] is Level.SUCCESS
    assert suggestion_text(overview) == ""
    assert output_text(overview) == "Nenhuma saída registrada."


def test_presenter_points_pending_suggestion_to_approval(harness: GuiHarness, tmp_path: Path) -> None:
    overview = _overview(harness, _stored(harness, tmp_path, suggested_profile="host-safe"))

    message, level = next_step(overview)

    assert overview.state is ToolState.PENDING_REVIEW
    assert "Revisar e aprovar" in message
    assert level is Level.WARNING
    assert "host-safe" in suggestion_text(overview)


def test_presenter_flags_changed_entrypoint_as_critical(harness: GuiHarness, tmp_path: Path) -> None:
    tool = _approve(harness, _stored(harness, tmp_path))
    harness.graph.infra.file_hasher.set(tmp_path / "main.py", content_hash("v2"))
    overview = _overview(harness, tool)
    rows = {row.label: row for row in overview_rows(overview)}

    assert overview.integrity is IntegrityStatus.CHANGED
    assert rows["Integridade"].level is Level.CRITICAL
    assert next_step(overview)[1] is Level.CRITICAL


def test_approved_profile_text_without_recorded_date(harness: GuiHarness) -> None:
    profile = harness.graph.profile("host-safe")

    assert approved_profile_text(None, None) == "Nenhum"
    assert approved_profile_text(profile, None).endswith(UNKNOWN_APPROVAL_DATE)
    assert "(host-safe), aprovado em" in approved_profile_text(profile, DEFAULT_NOW)


def test_parameter_form_set_values_fills_every_kind() -> None:
    form = ParameterForm(PARAMETERS)

    form.set_values((("file", "/evidencias/amostra.bin"), ("algorithm", "md5"), ("uppercase", "true")))

    assert form.values() == (("file", "/evidencias/amostra.bin"), ("algorithm", "md5"), ("uppercase", "true"))
    assert isinstance(form.input_for("algorithm"), QComboBox)
    assert isinstance(form.input_for("uppercase"), QCheckBox)


def test_parameter_form_ignores_unknown_names_and_choices() -> None:
    form = ParameterForm(PARAMETERS)

    form.set_values((("inexistente", "x"), ("algorithm", "crc32")))

    assert ("algorithm", "sha256") in form.values()


def test_execution_review_starts_with_values_from_tool_page(harness: GuiHarness, tmp_path: Path) -> None:
    tool = make_tool(tmp_path, id=7, parameters=PARAMETERS)

    dialog = ExecutionReviewDialog(harness.context, tool, initial_values=(("file", "/evidencias/a.bin"),))
    field = dialog.parameter_form.input_for("file")

    assert isinstance(field, QLineEdit)
    assert field.text() == "/evidencias/a.bin"


def test_catalog_opens_tool_page_and_returns(harness: GuiHarness, tmp_path: Path) -> None:
    tool = _approve(harness, _stored(harness, tmp_path, parameters=PARAMETERS))
    view = _catalog(harness)

    view.open_tool(tool.id or 0)
    harness.settle()

    assert view.showing_page
    assert view.page.tool_id == tool.id
    assert view.page.parameter_form is not None
    assert not view.page.approve_button.isVisibleTo(view.page)
    view.page.back_requested.emit()
    assert not view.showing_page


def test_tool_page_shows_approve_button_for_pending_suggestion(harness: GuiHarness, tmp_path: Path) -> None:
    tool = _stored(harness, tmp_path, suggested_profile="host-safe")
    view = _catalog(harness)

    view.open_tool(tool.id or 0)
    harness.settle()

    assert view.page.approve_button.isVisibleTo(view.page)


def test_tool_page_run_passes_filled_parameters(
    harness: GuiHarness, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = _approve(harness, _stored(harness, tmp_path, parameters=PARAMETERS))
    view = _catalog(harness)
    view.open_tool(tool.id or 0)
    harness.settle()
    captured: list[tuple[Tool, ParameterValues]] = []

    def record_run(_: ToolActions, target: Tool, values: ParameterValues = ()) -> None:
        captured.append((target, values))

    monkeypatch.setattr(ToolActions, "run", record_run)
    form = view.page.parameter_form
    assert form is not None
    form.set_values((("file", "/evidencias/amostra.bin"),))

    view.page.run_button.click()

    assert captured[0][0].id == tool.id
    assert ("file", "/evidencias/amostra.bin") in captured[0][1]


def test_tool_page_keeps_typed_parameters_on_reload(harness: GuiHarness, tmp_path: Path) -> None:
    tool = _approve(harness, _stored(harness, tmp_path, parameters=PARAMETERS))
    view = _catalog(harness)
    view.open_tool(tool.id or 0)
    harness.settle()
    form = view.page.parameter_form
    assert form is not None
    form.set_values((("file", "/evidencias/amostra.bin"),))

    view.refresh()
    harness.settle()

    assert view.page.parameter_form is form
    assert ("file", "/evidencias/amostra.bin") in form.values()


def test_search_returns_from_tool_page_to_catalog(harness: GuiHarness, tmp_path: Path) -> None:
    tool = _stored(harness, tmp_path)
    view = _catalog(harness)
    view.open_tool(tool.id or 0)
    harness.settle()

    view.set_search_text("hash")

    assert not view.showing_page

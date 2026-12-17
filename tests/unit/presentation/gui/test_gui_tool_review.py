from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtGui import QValidator
from PySide6.QtWidgets import QCheckBox, QLineEdit

from atrox.application.dto import ToolDetails
from atrox.domain.entities import ExecutionProfile, ParameterKind, ToolParameter
from atrox.domain.services import DEFAULT_EXECUTION_PROFILES
from atrox.domain.value_objects import SemanticVersion, ToolIdentifier
from atrox.presentation.gui.dialogs.parameter_form import ParameterForm
from atrox.presentation.gui.dialogs.profile_picker import ProfilePickerDialog
from atrox.presentation.gui.pages.tools.details_panel import describe_parameters, detail_rows, suggested_profile_row
from atrox.presentation.gui.pages.tools.tool_actions import awaits_approval, suggested_profile
from atrox.presentation.gui.theme import Level
from tests.fakes import make_tool

pytestmark = pytest.mark.gui


@pytest.fixture
def profiles() -> tuple[ExecutionProfile, ...]:
    return tuple(replace(profile, id=index) for index, profile in enumerate(DEFAULT_EXECUTION_PROFILES, start=1))


def _profile(profiles: tuple[ExecutionProfile, ...], slug: str) -> ExecutionProfile:
    return next(profile for profile in profiles if profile.slug == slug)


def test_suggested_profile_awaits_approval_until_assigned(
    tmp_path: Path, profiles: tuple[ExecutionProfile, ...]
) -> None:
    host_safe = _profile(profiles, "host-safe")
    pending = make_tool(tmp_path, suggested_profile="host-safe")
    approved = make_tool(tmp_path, suggested_profile="host-safe", execution_profile_id=host_safe.id)

    assert suggested_profile(pending, profiles) == host_safe
    assert awaits_approval(pending, profiles)
    assert not awaits_approval(approved, profiles)
    assert not awaits_approval(make_tool(tmp_path), profiles)
    assert not awaits_approval(make_tool(tmp_path, suggested_profile="removido"), profiles)


def test_detail_rows_show_manifest_identity_and_pending_suggestion(
    tmp_path: Path, profiles: tuple[ExecutionProfile, ...]
) -> None:
    tool = make_tool(
        tmp_path,
        manifest_id=ToolIdentifier("forensics.hash_identifier"),
        suggested_profile="host-safe",
        minimum_atrox_version=SemanticVersion(0, 1, 0),
    )
    details = ToolDetails(
        tool=tool,
        category=None,
        profile=None,
        recent_executions=(),
        suggested_profile=_profile(profiles, "host-safe"),
    )

    rows = {row.label: row for row in detail_rows(details)}

    assert rows["Identificador"].value == "forensics.hash_identifier"
    assert rows["ATROX mínimo"].value == "0.1.0"
    assert rows["Perfil sugerido"].level is Level.WARNING
    assert "Revisar e aprovar" in rows["Perfil sugerido"].value


def test_suggested_row_marks_approved_profile(tmp_path: Path, profiles: tuple[ExecutionProfile, ...]) -> None:
    host_safe = _profile(profiles, "host-safe")
    tool = make_tool(tmp_path, suggested_profile="host-safe", execution_profile_id=host_safe.id)
    details = ToolDetails(
        tool=tool, category=None, profile=host_safe, recent_executions=(), suggested_profile=host_safe
    )

    row = suggested_profile_row(details)

    assert row.value == "host-safe (aprovado)"
    assert row.level is Level.SUCCESS


def test_picker_preselects_suggestion_but_still_requires_review(
    tmp_path: Path, profiles: tuple[ExecutionProfile, ...]
) -> None:
    host_safe = _profile(profiles, "host-safe")
    tool = make_tool(tmp_path, name="hash", suggested_profile="host-safe")

    dialog = ProfilePickerDialog(tool, profiles, suggested=host_safe)

    assert dialog.windowTitle() == "Revisar e aprovar: hash"
    assert dialog.selected_profile_id() == host_safe.id
    assert not dialog.accept_button.isEnabled()
    dialog.deleteLater()


FORM_PARAMETERS = (
    ToolParameter("file", ParameterKind.FILE, label="Arquivo", flag="--file", required=True),
    ToolParameter("mode", ParameterKind.CHOICE, flag="--mode", choices=("rapido", "completo"), default="rapido"),
    ToolParameter("level", ParameterKind.CHOICE, flag="--level", choices=("1", "2")),
    ToolParameter("count", ParameterKind.INTEGER, flag="--count", default="3"),
    ToolParameter("verbose", ParameterKind.FLAG, flag="--verbose"),
)


def test_parameter_form_collects_only_informed_values() -> None:
    form = ParameterForm(FORM_PARAMETERS)
    file_row = form.input_for("file")
    count = form.input_for("count")
    verbose = form.input_for("verbose")
    assert isinstance(file_row, QLineEdit)
    assert isinstance(count, QLineEdit)
    assert isinstance(verbose, QCheckBox)

    assert form.values() == (("mode", "rapido"), ("verbose", "false"))

    file_row.setText("/evidencias/a.bin")
    count.setText("7")
    verbose.setChecked(True)
    validator = count.validator()

    assert form.values() == (("file", "/evidencias/a.bin"), ("mode", "rapido"), ("count", "7"), ("verbose", "true"))
    assert validator is not None
    assert validator.validate("abc", 0)[0] is QValidator.State.Invalid
    form.deleteLater()


def test_details_describe_parameters(tmp_path: Path) -> None:
    assert describe_parameters(()) == "Somente argumentos livres"
    assert describe_parameters(FORM_PARAMETERS[:2]) == "Arquivo (arquivo, obrigatório); mode (opção)"

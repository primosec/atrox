from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QCheckBox

from atrox.domain.value_objects import OutputStream
from atrox.presentation.gui.dialogs.login import LoginDialog
from atrox.presentation.gui.dialogs.setup import SetupDialog
from atrox.presentation.gui.session_guard import IdleGuard
from atrox.presentation.gui.startup import StartupFlow
from atrox.presentation.gui.widgets.console_view import ConsoleView, StreamFilter
from atrox.presentation.gui.widgets.password_field import PasswordField
from tests.fakes import STRONG_PASSWORD
from tests.unit.presentation.gui.gui_support import GuiHarness

pytestmark = pytest.mark.gui


def _acknowledgement(dialog: SetupDialog) -> QCheckBox:
    checkbox = dialog.findChild(QCheckBox)
    assert checkbox is not None
    return checkbox


def _is_revealed(field: PasswordField) -> bool:
    return field.is_revealed


def _is_armed(guard: IdleGuard) -> bool:
    return guard.armed


def test_startup_shows_setup_before_initialization(fresh_harness: GuiHarness) -> None:
    assert isinstance(StartupFlow(fresh_harness.context).create_dialog(), SetupDialog)


def test_startup_shows_login_after_initialization(harness: GuiHarness) -> None:
    harness.container.auth.logout()

    assert isinstance(StartupFlow(harness.context).create_dialog(), LoginDialog)


def test_setup_requires_strong_matching_password_and_acknowledgement(fresh_harness: GuiHarness) -> None:
    dialog = SetupDialog(fresh_harness.context)
    password, confirmation = dialog.findChildren(PasswordField)
    acknowledge = _acknowledgement(dialog)

    password.set_text("curta")
    confirmation.set_text("curta")
    acknowledge.setChecked(True)
    assert not dialog.submit_button.isEnabled()

    password.set_text(STRONG_PASSWORD)
    confirmation.set_text(STRONG_PASSWORD)
    acknowledge.setChecked(False)
    assert not dialog.submit_button.isEnabled()

    acknowledge.setChecked(True)
    assert dialog.submit_button.isEnabled()


def test_setup_creates_vault_and_clears_fields(fresh_harness: GuiHarness) -> None:
    dialog = SetupDialog(fresh_harness.context)
    password, confirmation = dialog.findChildren(PasswordField)
    password.set_text(STRONG_PASSWORD)
    confirmation.set_text(STRONG_PASSWORD)
    _acknowledgement(dialog).setChecked(True)

    dialog.submit_button.click()
    fresh_harness.settle()

    assert fresh_harness.container.auth.is_initialized
    assert password.text() == ""
    assert confirmation.text() == ""


def test_password_field_toggles_visibility() -> None:
    field = PasswordField()
    field.set_reveal(True)
    assert _is_revealed(field)
    field.clear()
    assert not _is_revealed(field)
    assert field.text() == ""


def test_idle_guard_arms_and_suspends() -> None:
    guard = IdleGuard()
    guard.set_timeout_minutes(0)
    assert not _is_armed(guard)

    guard.set_timeout_minutes(5)
    assert _is_armed(guard)
    assert guard.interval_ms == 300_000

    guard.suspend()
    guard.eventFilter(QObject(), QEvent(QEvent.Type.KeyPress))
    assert not _is_armed(guard)

    guard.resume()
    assert _is_armed(guard)


def test_console_separates_streams_with_filter() -> None:
    console = ConsoleView()
    console.append(OutputStream.STDOUT, "saida padrao\n")
    console.append(OutputStream.STDERR, "erro\n")

    assert console.visible_text() == "saida padrao\nerro\n"
    console.set_filter(StreamFilter.STDERR)
    assert console.visible_text() == "erro\n"
    console.set_filter(StreamFilter.STDOUT)
    assert console.visible_text() == "saida padrao\n"
    console.clear()
    assert console.visible_text() == ""

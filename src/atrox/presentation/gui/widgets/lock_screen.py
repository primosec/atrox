from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from atrox.presentation.gui.presenters.formatting import format_countdown
from atrox.presentation.gui.theme import app_logo
from atrox.presentation.gui.widgets.lockout_countdown import LockoutCountdown
from atrox.presentation.gui.widgets.password_field import PasswordField
from atrox.presentation.gui.widgets.style import ButtonVariant, make_button

PANEL_WIDTH = 420
LOGO_SIZE = 112


class LockScreen(QFrame):
    unlock_requested = Signal(str)
    quit_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("LockScreen")
        self._password = PasswordField("Senha de acesso")
        self._password.submitted.connect(self._submit)
        self._error = QLabel("")
        self._error.setObjectName("FieldError")
        self._error.setWordWrap(True)
        self._unlock = make_button("Desbloquear", self._submit, variant=ButtonVariant.PRIMARY)
        self._quit = make_button("Encerrar ATROX", self.quit_requested.emit)
        self._countdown = LockoutCountdown(self)
        self._countdown.ticked.connect(self._show_lockout)
        self._countdown.expired.connect(self._end_lockout)
        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(self._panel())

    @property
    def unlock_button(self) -> QPushButton:
        return self._unlock

    def reset(self) -> None:
        self._password.clear()
        self._error.clear()
        self.set_busy(False)
        self._password.setFocus()

    def set_busy(self, busy: bool) -> None:
        self._password.setEnabled(not busy)
        self._unlock.setEnabled(not busy and not self._countdown.active)
        self._unlock.setText("Verificando" if busy else "Desbloquear")

    def show_error(self, message: str) -> None:
        self._error.setText(message)

    def start_lockout(self, seconds: int) -> None:
        self._countdown.start(seconds)

    def _panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("LockPanel")
        panel.setFixedWidth(PANEL_WIDTH)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(28, 28, 28, 24)
        layout.setSpacing(12)
        logo = QLabel()
        logo.setPixmap(app_logo(LOGO_SIZE))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("Sessão bloqueada")
        title.setObjectName("PageTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint = QLabel("Tarefas autorizadas continuam em execução. Informe a senha para retomar a sessão.")
        hint.setProperty("role", "secondary")
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for widget in (logo, title, hint, self._password, self._error, self._unlock, self._quit):
            layout.addWidget(widget)
        return panel

    def _submit(self) -> None:
        password = self._password.text()
        self._password.clear()
        if self._countdown.active:
            return
        if not password:
            self.show_error("Informe a senha para desbloquear.")
            return
        self.set_busy(True)
        self.unlock_requested.emit(password)

    def _show_lockout(self, remaining: int) -> None:
        self._unlock.setEnabled(False)
        self._error.setText(f"Muitas tentativas. Tente novamente em {format_countdown(remaining)}.")

    def _end_lockout(self) -> None:
        self._error.clear()
        self._unlock.setEnabled(True)

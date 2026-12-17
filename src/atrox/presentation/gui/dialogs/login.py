from __future__ import annotations

from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout, QWidget

from atrox.domain.errors import AccountLockedError, InvalidCredentialsError
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.dialogs.auth_header import auth_header
from atrox.presentation.gui.dialogs.forms import dialog_buttons
from atrox.presentation.gui.feedback import describe_error
from atrox.presentation.gui.presenters.formatting import format_countdown
from atrox.presentation.gui.widgets.lockout_countdown import LockoutCountdown
from atrox.presentation.gui.widgets.password_field import PasswordField

GENERIC_FAILURE = "Não foi possível autenticar. Verifique a senha e tente novamente."


class LoginDialog(QDialog):
    def __init__(self, context: GuiContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._context = context
        self._busy = False
        self.setWindowTitle("ATROX: acesso")
        self.setMinimumWidth(460)
        self._password = PasswordField("Senha de acesso")
        self._password.submitted.connect(self._submit)
        self._password.text_changed.connect(self._update_state)
        self._error = QLabel()
        self._error.setObjectName("FieldError")
        self._error.setWordWrap(True)
        self._countdown = LockoutCountdown(self)
        self._countdown.ticked.connect(self._show_lockout)
        self._countdown.expired.connect(self._end_lockout)
        buttons, self._submit_button = dialog_buttons("Entrar", "Sair")
        buttons.accepted.connect(self._submit)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)
        layout.addLayout(auth_header("ATROX", "Informe a senha para abrir o cofre local."))
        for widget in (self._password, self._error, buttons):
            layout.addWidget(widget)
        self._update_state()
        self._load_lockout()

    @property
    def submit_button(self) -> QPushButton:
        return self._submit_button

    def _load_lockout(self) -> None:
        self._context.tasks.run(
            self._context.container.auth.lockout_remaining_seconds,
            on_success=self._apply_lockout,
            on_error=self._on_error,
        )

    def _apply_lockout(self, seconds: int) -> None:
        if seconds > 0:
            self._countdown.start(seconds)

    def _update_state(self) -> None:
        ready = bool(self._password.text()) and not self._busy and not self._countdown.active
        self._submit_button.setEnabled(ready)

    def _submit(self) -> None:
        password = self._password.text()
        self._password.clear()
        if not password or self._busy or self._countdown.active:
            return
        self._set_busy(True)
        self._context.tasks.run(
            lambda: self._context.container.auth.login(password),
            on_success=lambda _: self.accept(),
            on_error=self._on_error,
        )

    def _on_error(self, error: BaseException) -> None:
        self._set_busy(False)
        if isinstance(error, AccountLockedError):
            self._countdown.start(error.retry_after_seconds)
            return
        if isinstance(error, InvalidCredentialsError):
            self._error.setText(GENERIC_FAILURE)
            self._load_lockout()
            return
        self._error.setText(describe_error(error))

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._password.setEnabled(not busy)
        self._submit_button.setText("Verificando" if busy else "Entrar")
        self._update_state()

    def _show_lockout(self, remaining: int) -> None:
        self._error.setText(f"Acesso bloqueado temporariamente. Tente novamente em {format_countdown(remaining)}.")
        self._update_state()

    def _end_lockout(self) -> None:
        self._error.clear()
        self._update_state()

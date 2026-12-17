from __future__ import annotations

from PySide6.QtWidgets import QDialog, QLabel, QVBoxLayout, QWidget

from atrox.domain.services import PasswordPolicy
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.dialogs.forms import dialog_buttons
from atrox.presentation.gui.feedback import describe_error
from atrox.presentation.gui.theme import Level
from atrox.presentation.gui.widgets.banner import Banner
from atrox.presentation.gui.widgets.password_feedback import PasswordFeedback
from atrox.presentation.gui.widgets.password_field import PasswordField

REKEY_NOTICE = (
    "A troca de senha recriptografa o banco com uma nova chave. Backups antigos continuam protegidos "
    "pela senha anterior. Não interrompa o aplicativo durante a operação."
)


class ChangePasswordDialog(QDialog):
    def __init__(self, context: GuiContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._context = context
        self.setWindowTitle("Alterar senha de acesso")
        self.setMinimumWidth(520)
        self._current = PasswordField("Senha atual")
        self._new = PasswordField("Nova senha")
        self._confirmation = PasswordField("Confirme a nova senha")
        self._feedback = PasswordFeedback(PasswordPolicy())
        self._error = QLabel()
        self._error.setObjectName("FieldError")
        self._error.setWordWrap(True)
        buttons, self._accept = dialog_buttons("Alterar senha")
        buttons.accepted.connect(self._submit)
        buttons.rejected.connect(self.reject)
        for field in (self._current, self._new, self._confirmation):
            field.text_changed.connect(self._update_state)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(Banner(REKEY_NOTICE, Level.WARNING))
        for widget in (self._current, self._new, self._confirmation, self._feedback, self._error, buttons):
            layout.addWidget(widget)
        self._update_state()

    def _ready(self) -> bool:
        valid = self._feedback.evaluate(self._new.text(), self._confirmation.text())
        return valid and bool(self._current.text())

    def _update_state(self) -> None:
        self._accept.setEnabled(self._ready())

    def _submit(self) -> None:
        if not self._ready():
            return
        current, new, confirmation = self._current.text(), self._new.text(), self._confirmation.text()
        for field in (self._current, self._new, self._confirmation):
            field.clear()
        self._accept.setEnabled(False)
        self._accept.setText("Alterando")
        self._context.tasks.run(
            lambda: self._context.container.auth.change_password(current, new, confirmation),
            on_success=lambda _: self.accept(),
            on_error=self._on_error,
        )

    def _on_error(self, error: BaseException) -> None:
        self._accept.setText("Alterar senha")
        self._error.setText(describe_error(error))
        self._update_state()

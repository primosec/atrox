from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QDialog, QLabel, QPushButton, QVBoxLayout, QWidget

from atrox.domain.services import PasswordPolicy
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.dialogs.auth_header import auth_header
from atrox.presentation.gui.dialogs.forms import dialog_buttons
from atrox.presentation.gui.feedback import describe_error
from atrox.presentation.gui.theme import Level
from atrox.presentation.gui.widgets.banner import Banner
from atrox.presentation.gui.widgets.password_feedback import PasswordFeedback
from atrox.presentation.gui.widgets.password_field import PasswordField

RECOVERY_WARNING = (
    "Não existe recuperação de senha. A senha deriva a chave que protege o banco de dados: "
    "se ela for perdida, os dados do ATROX se tornam irrecuperáveis. Guarde-a em um gerenciador de senhas."
)
ENCRYPTED_NOTICE = (
    "SQLCipher disponível: o banco será criado criptografado com uma chave derivada da senha por Argon2id."
)
UNENCRYPTED_NOTICE = (
    "SQLCipher indisponível neste ambiente: o banco será criado sem criptografia. A senha continuará "
    "protegendo o acesso ao aplicativo, mas o arquivo do banco poderá ser lido por quem tiver acesso ao disco."
)


class SetupDialog(QDialog):
    def __init__(self, context: GuiContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._context = context
        self.setWindowTitle("ATROX: configuração inicial")
        self.setMinimumWidth(560)
        self._password = PasswordField("Nova senha")
        self._confirmation = PasswordField("Confirme a senha")
        self._feedback = PasswordFeedback(PasswordPolicy())
        self._acknowledge = QCheckBox("Entendo que a senha não pode ser recuperada")
        self._error = QLabel()
        self._error.setObjectName("FieldError")
        self._error.setWordWrap(True)
        buttons, self._submit_button = dialog_buttons("Criar cofre e continuar", "Sair")
        buttons.accepted.connect(self._submit)
        buttons.rejected.connect(self.reject)
        for signal in (self._password.text_changed, self._confirmation.text_changed):
            signal.connect(self._update_state)
        self._acknowledge.toggled.connect(self._update_state)
        self._confirmation.submitted.connect(self._submit)
        self._build_layout(buttons)
        self._update_state()

    @property
    def submit_button(self) -> QPushButton:
        return self._submit_button

    def _build_layout(self, buttons: QWidget) -> None:
        encrypted = self._context.container.auth.encryption_available
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)
        layout.addLayout(
            auth_header(
                "Bem-vindo ao ATROX",
                "Defina a senha de acesso. Ela protege o aplicativo e deriva a chave do banco de dados local.",
            )
        )
        layout.addWidget(Banner(RECOVERY_WARNING, Level.CRITICAL))
        layout.addWidget(
            Banner(ENCRYPTED_NOTICE, Level.SUCCESS) if encrypted else Banner(UNENCRYPTED_NOTICE, Level.WARNING)
        )
        for widget in (self._password, self._confirmation, self._feedback, self._acknowledge, self._error, buttons):
            layout.addWidget(widget)

    def _is_ready(self) -> bool:
        valid = self._feedback.evaluate(self._password.text(), self._confirmation.text())
        return valid and self._acknowledge.isChecked()

    def _update_state(self) -> None:
        self._submit_button.setEnabled(self._is_ready())

    def _submit(self) -> None:
        if not self._is_ready():
            return
        password = self._password.text()
        confirmation = self._confirmation.text()
        self._password.clear()
        self._confirmation.clear()
        self._set_busy(True)
        self._context.tasks.run(
            lambda: self._context.container.auth.initialize(password, confirmation),
            on_success=lambda _: self.accept(),
            on_error=self._on_error,
        )

    def _on_error(self, error: BaseException) -> None:
        self._set_busy(False)
        self._error.setText(describe_error(error))

    def _set_busy(self, busy: bool) -> None:
        self._submit_button.setText("Criando cofre" if busy else "Criar cofre e continuar")
        for widget in (self._password, self._confirmation, self._acknowledge):
            widget.setEnabled(not busy)
        self._submit_button.setEnabled(not busy and self._is_ready())

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QToolButton, QWidget

SHOW_TEXT = "Mostrar"
HIDE_TEXT = "Ocultar"
MAX_PASSWORD_LENGTH = 1_024


class PasswordField(QWidget):
    text_changed = Signal(str)
    submitted = Signal()

    def __init__(self, placeholder: str = "Senha", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self._input = QLineEdit()
        self._input.setPlaceholderText(placeholder)
        self._input.setEchoMode(QLineEdit.EchoMode.Password)
        self._input.setMaxLength(MAX_PASSWORD_LENGTH)
        self._input.textChanged.connect(self.text_changed)
        self._input.returnPressed.connect(self.submitted)
        self._toggle = QToolButton()
        self._toggle.setText(SHOW_TEXT)
        self._toggle.setCheckable(True)
        self._toggle.setToolTip("Mostrar ou ocultar a senha digitada")
        self._toggle.toggled.connect(self._apply_visibility)
        layout.addWidget(self._input, 1)
        layout.addWidget(self._toggle)
        self.setFocusProxy(self._input)

    @property
    def is_revealed(self) -> bool:
        return self._toggle.isChecked()

    def text(self) -> str:
        return self._input.text()

    def set_text(self, text: str) -> None:
        self._input.setText(text)

    def clear(self) -> None:
        self._input.clear()
        self._toggle.setChecked(False)

    def set_reveal(self, revealed: bool) -> None:
        self._toggle.setChecked(revealed)

    def _apply_visibility(self, revealed: bool) -> None:
        mode = QLineEdit.EchoMode.Normal if revealed else QLineEdit.EchoMode.Password
        self._input.setEchoMode(mode)
        self._toggle.setText(HIDE_TEXT if revealed else SHOW_TEXT)

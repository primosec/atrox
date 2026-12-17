from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from atrox.domain.errors import WeakPasswordError
from atrox.domain.services import PasswordPolicy
from atrox.presentation.gui.theme import Level, level_color


class PasswordFeedback(QWidget):
    def __init__(self, policy: PasswordPolicy, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._policy = policy
        self._strength = QLabel()
        self._strength.setWordWrap(True)
        self._match = QLabel()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(self._strength)
        layout.addWidget(self._match)
        self.evaluate("", "")

    def evaluate(self, password: str, confirmation: str) -> bool:
        strong = self._show_strength(password)
        matches = self._show_match(password, confirmation)
        return strong and matches

    def strength_text(self) -> str:
        return self._strength.text()

    def _show_strength(self, password: str) -> bool:
        if not password:
            self._set(
                self._strength,
                f"Use pelo menos {self._policy.min_length} caracteres com três tipos diferentes "
                f"ou uma frase-senha com {self._policy.passphrase_length} caracteres ou mais.",
                Level.NEUTRAL,
            )
            return False
        try:
            self._policy.validate(password)
        except WeakPasswordError as error:
            self._set(self._strength, str(error), Level.WARNING)
            return False
        self._set(self._strength, "A senha atende à política de segurança.", Level.SUCCESS)
        return True

    def _show_match(self, password: str, confirmation: str) -> bool:
        if not confirmation:
            self._match.clear()
            return False
        if password == confirmation:
            self._set(self._match, "As senhas conferem.", Level.SUCCESS)
            return True
        self._set(self._match, "As senhas não conferem.", Level.CRITICAL)
        return False

    @staticmethod
    def _set(label: QLabel, text: str, level: Level) -> None:
        label.setText(text)
        label.setStyleSheet(f"color: {level_color(level)};")

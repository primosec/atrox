from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QWidget

from atrox.presentation.gui.theme import Level
from atrox.presentation.gui.widgets.style import set_level


class Banner(QFrame):
    def __init__(self, text: str = "", level: Level = Level.ACCENT, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Banner")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        self._label = QLabel(text)
        self._label.setWordWrap(True)
        layout.addWidget(self._label, 1)
        set_level(self, level)

    def set_message(self, text: str, level: Level) -> None:
        self._label.setText(text)
        set_level(self, level)
        self.setVisible(bool(text))

    def text(self) -> str:
        return self._label.text()

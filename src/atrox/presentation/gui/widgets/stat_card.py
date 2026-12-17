from __future__ import annotations

from PySide6.QtWidgets import QLabel, QWidget

from atrox.presentation.gui.theme import Level
from atrox.presentation.gui.widgets.card import Card
from atrox.presentation.gui.widgets.style import set_level


class StatCard(Card):
    def __init__(self, caption: str, parent: QWidget | None = None) -> None:
        super().__init__(parent=parent)
        self._value = QLabel("0")
        self._value.setObjectName("StatValue")
        self._caption = QLabel(caption)
        self._caption.setObjectName("StatCaption")
        self._detail = QLabel("")
        self._detail.setProperty("role", "secondary")
        self._detail.setWordWrap(True)
        self.add_widget(self._caption)
        self.add_widget(self._value)
        self.add_widget(self._detail)
        self.setMinimumWidth(180)

    def set_value(self, value: str, level: Level = Level.NEUTRAL, detail: str = "") -> None:
        self._value.setText(value)
        set_level(self._value, level)
        self._detail.setText(detail)
        self._detail.setVisible(bool(detail))

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QWidget

from atrox.presentation.gui.theme import Level
from atrox.presentation.gui.widgets.card import Card
from atrox.presentation.gui.widgets.pill import Pill

DEVELOPMENT_LABEL = "Em desenvolvimento"


class DevelopmentNotice(Card):
    def __init__(self, title: str, description: str, parent: QWidget | None = None) -> None:
        super().__init__(title, parent)
        self.add_header_widget(Pill(DEVELOPMENT_LABEL, Level.WARNING))
        text = QLabel(description)
        text.setProperty("role", "secondary")
        text.setWordWrap(True)
        self.add_widget(text)

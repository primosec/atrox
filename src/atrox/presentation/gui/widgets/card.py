from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget


class Card(QFrame):
    def __init__(self, title: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(16, 14, 16, 14)
        self._layout.setSpacing(10)
        self._header = QHBoxLayout()
        self._title = QLabel(title)
        self._title.setObjectName("CardTitle")
        self._header.addWidget(self._title)
        self._header.addStretch(1)
        if title:
            self._layout.addLayout(self._header)

    @property
    def body(self) -> QVBoxLayout:
        return self._layout

    def add_widget(self, widget: QWidget, stretch: int = 0) -> None:
        self._layout.addWidget(widget, stretch)

    def add_header_widget(self, widget: QWidget) -> None:
        self._header.addWidget(widget)

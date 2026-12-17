from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QWidget

from atrox.presentation.gui.theme import DARK_PALETTE, Level, level_color
from atrox.presentation.gui.widgets.card import Card

ListEntry = tuple[str, Level | None]
DEFAULT_LIST_HEIGHT = 200


class ListCard(Card):
    def __init__(self, title: str, empty_text: str, parent: QWidget | None = None) -> None:
        super().__init__(title, parent)
        self._empty_text = empty_text
        self._list = QListWidget()
        self._list.setWordWrap(True)
        self._list.setMinimumHeight(DEFAULT_LIST_HEIGHT)
        self._list.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        self.add_widget(self._list, 1)

    def set_entries(self, entries: Sequence[ListEntry]) -> None:
        self._list.clear()
        if not entries:
            item = QListWidgetItem(self._empty_text)
            item.setForeground(QColor(DARK_PALETTE.text_secondary))
            self._list.addItem(item)
            return
        for text, level in entries:
            item = QListWidgetItem(text)
            if level is not None:
                item.setForeground(QColor(level_color(level)))
            self._list.addItem(item)

    def entry_texts(self) -> list[str]:
        return [self._list.item(row).text() for row in range(self._list.count())]

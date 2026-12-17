from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from atrox import __version__
from atrox.presentation.gui.navigation import NavigationEntry, PageKey
from atrox.presentation.gui.theme import app_logo

SIDEBAR_WIDTH = 220
LOGO_SIZE = 34


class Sidebar(QFrame):
    navigated = Signal(object)

    def __init__(self, entries: Sequence[NavigationEntry], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(SIDEBAR_WIDTH)
        self._buttons: dict[PageKey, QPushButton] = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 16, 0, 12)
        layout.setSpacing(2)
        layout.addLayout(self._brand())
        layout.addSpacing(18)
        for entry in entries:
            layout.addWidget(self._nav_button(entry))
        layout.addStretch(1)
        version = QLabel(f"Versão {__version__}")
        version.setObjectName("BrandCaption")
        version.setContentsMargins(18, 0, 18, 0)
        layout.addWidget(version)

    def select(self, key: PageKey) -> None:
        button = self._buttons.get(key)
        if button is not None:
            button.setChecked(True)

    def button_for(self, key: PageKey) -> QPushButton:
        return self._buttons[key]

    def _brand(self) -> QHBoxLayout:
        logo = QLabel()
        logo.setPixmap(app_logo(LOGO_SIZE))
        name = QLabel("ATROX")
        name.setObjectName("Brand")
        caption = QLabel("CyberSec Workbench")
        caption.setObjectName("BrandCaption")
        texts = QVBoxLayout()
        texts.setSpacing(0)
        texts.addWidget(name)
        texts.addWidget(caption)
        row = QHBoxLayout()
        row.setContentsMargins(18, 0, 18, 0)
        row.setSpacing(10)
        row.addWidget(logo, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addLayout(texts)
        row.addStretch(1)
        return row

    def _nav_button(self, entry: NavigationEntry) -> QPushButton:
        button = QPushButton(entry.label)
        button.setObjectName("NavButton")
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda: self.navigated.emit(entry.key))
        self._group.addButton(button)
        self._buttons[entry.key] = button
        return button

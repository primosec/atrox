from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout

from atrox.presentation.gui.theme import app_logo

LOGO_SIZE = 72


def auth_header(title: str, subtitle: str) -> QHBoxLayout:
    logo = QLabel()
    logo.setPixmap(app_logo(LOGO_SIZE))
    heading = QLabel(title)
    heading.setObjectName("PageTitle")
    caption = QLabel(subtitle)
    caption.setProperty("role", "secondary")
    caption.setWordWrap(True)
    texts = QVBoxLayout()
    texts.setSpacing(2)
    texts.addWidget(heading)
    texts.addWidget(caption)
    row = QHBoxLayout()
    row.setSpacing(14)
    row.addWidget(logo, 0, Qt.AlignmentFlag.AlignTop)
    row.addLayout(texts, 1)
    return row

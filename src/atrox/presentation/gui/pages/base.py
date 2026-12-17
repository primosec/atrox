from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from atrox.presentation.gui.context import GuiContext


class Page(QWidget):
    def __init__(self, context: GuiContext, title: str, subtitle: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._context = context
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)
        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        heading = QLabel(title)
        heading.setObjectName("PageTitle")
        titles.addWidget(heading)
        if subtitle:
            caption = QLabel(subtitle)
            caption.setObjectName("PageSubtitle")
            caption.setWordWrap(True)
            titles.addWidget(caption)
        header.addLayout(titles, 1)
        self._actions = QHBoxLayout()
        self._actions.setSpacing(8)
        header.addLayout(self._actions)
        root.addLayout(header)
        self._content = QVBoxLayout()
        self._content.setSpacing(12)
        root.addLayout(self._content, 1)

    @property
    def context(self) -> GuiContext:
        return self._context

    @property
    def content(self) -> QVBoxLayout:
        return self._content

    def add_header_action(self, widget: QWidget) -> None:
        self._actions.addWidget(widget)

    def on_activated(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        return None

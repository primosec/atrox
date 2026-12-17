from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from atrox.presentation.gui.widgets.style import make_button


class EmptyState(QWidget):
    def __init__(
        self,
        title: str,
        message: str = "",
        *,
        action_text: str = "",
        on_action: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 24, 16, 24)
        layout.setSpacing(8)
        layout.addStretch(1)
        self._title = QLabel(title)
        self._title.setObjectName("EmptyTitle")
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._message = QLabel(message)
        self._message.setObjectName("EmptyMessage")
        self._message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._message.setWordWrap(True)
        layout.addWidget(self._title)
        layout.addWidget(self._message)
        if action_text and on_action is not None:
            layout.addWidget(make_button(action_text, on_action), 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)

    def set_message(self, title: str, message: str) -> None:
        self._title.setText(title)
        self._message.setText(message)

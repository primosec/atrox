from __future__ import annotations

import sys

from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QTextBrowser, QWidget

if sys.version_info >= (3, 12):
    from typing import override
else:
    from typing_extensions import override


class SafeMarkdownView(QTextBrowser):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.setReadOnly(True)

    def show_markdown(self, markdown: str) -> None:
        self.setMarkdown(markdown)

    @override
    def loadResource(self, resource_type: int, name: QUrl | str) -> object:
        return None

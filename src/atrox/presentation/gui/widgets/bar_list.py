from __future__ import annotations

import sys
from collections.abc import Sequence

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from atrox.presentation.gui.theme import DARK_PALETTE

if sys.version_info >= (3, 12):
    from typing import override
else:
    from typing_extensions import override

ROW_HEIGHT = 28
LABEL_WIDTH = 150
COUNT_WIDTH = 48
BAR_HEIGHT = 10


class BarList(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._items: tuple[tuple[str, int], ...] = ()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    @property
    def items(self) -> tuple[tuple[str, int], ...]:
        return self._items

    def set_items(self, items: Sequence[tuple[str, int]]) -> None:
        self._items = tuple(items)
        self.setFixedHeight(max(len(self._items), 1) * ROW_HEIGHT)
        self.updateGeometry()
        self.update()

    @override
    def sizeHint(self) -> QSize:
        return QSize(360, max(len(self._items), 1) * ROW_HEIGHT)

    @override
    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        maximum = max((count for _, count in self._items), default=0)
        for row, (label, count) in enumerate(self._items):
            self._paint_row(painter, row, label, count, maximum)
        painter.end()

    def _paint_row(self, painter: QPainter, row: int, label: str, count: int, maximum: int) -> None:
        top = row * ROW_HEIGHT
        track_width = max(self.width() - LABEL_WIDTH - COUNT_WIDTH - 16, 10)
        painter.setPen(QColor(DARK_PALETTE.text_secondary))
        label_rect = QRectF(0, top, LABEL_WIDTH - 8, ROW_HEIGHT)
        elided = painter.fontMetrics().elidedText(label, Qt.TextElideMode.ElideRight, LABEL_WIDTH - 8)
        painter.drawText(label_rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), elided)
        bar_top = top + (ROW_HEIGHT - BAR_HEIGHT) / 2
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(DARK_PALETTE.border))
        painter.drawRoundedRect(QRectF(LABEL_WIDTH, bar_top, track_width, BAR_HEIGHT), 4, 4)
        filled = track_width * count / maximum if maximum else 0
        painter.setBrush(QColor(DARK_PALETTE.accent))
        painter.drawRoundedRect(QRectF(LABEL_WIDTH, bar_top, filled, BAR_HEIGHT), 4, 4)
        painter.setPen(QColor(DARK_PALETTE.text))
        count_rect = QRectF(LABEL_WIDTH + track_width + 8, top, COUNT_WIDTH, ROW_HEIGHT)
        painter.drawText(count_rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight), str(count))

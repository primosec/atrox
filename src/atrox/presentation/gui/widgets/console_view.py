from __future__ import annotations

from collections import deque
from enum import StrEnum

from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPlainTextEdit, QVBoxLayout, QWidget

from atrox.domain.value_objects import OutputStream
from atrox.presentation.gui.theme import DARK_PALETTE, monospace_font

MAX_STORED_CHUNKS = 20_000
MAX_VISIBLE_BLOCKS = 50_000


class StreamFilter(StrEnum):
    ALL = "all"
    STDOUT = "stdout"
    STDERR = "stderr"


_FILTER_LABELS: tuple[tuple[StreamFilter, str], ...] = (
    (StreamFilter.ALL, "stdout e stderr"),
    (StreamFilter.STDOUT, "Somente stdout"),
    (StreamFilter.STDERR, "Somente stderr"),
)


class ConsoleView(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._chunks: deque[tuple[OutputStream, str]] = deque(maxlen=MAX_STORED_CHUNKS)
        self._filter = StreamFilter.ALL
        self._formats = {
            OutputStream.STDOUT: self._format(DARK_PALETTE.text),
            OutputStream.STDERR: self._format(DARK_PALETTE.critical),
        }
        self._selector = QComboBox()
        for value, label in _FILTER_LABELS:
            self._selector.addItem(label, value)
        self._selector.currentIndexChanged.connect(self._on_filter_changed)
        self._editor = QPlainTextEdit()
        self._editor.setObjectName("Console")
        self._editor.setReadOnly(True)
        self._editor.setFont(monospace_font())
        self._editor.setMaximumBlockCount(MAX_VISIBLE_BLOCKS)
        self._editor.setUndoRedoEnabled(False)
        self._build_layout()

    @property
    def stream_filter(self) -> StreamFilter:
        return self._filter

    def append(self, stream: OutputStream, chunk: str) -> None:
        self._chunks.append((stream, chunk))
        if self._accepts(stream):
            self._write(stream, chunk)

    def clear(self) -> None:
        self._chunks.clear()
        self._editor.clear()

    def visible_text(self) -> str:
        return self._editor.toPlainText()

    def set_filter(self, stream_filter: StreamFilter) -> None:
        index = self._selector.findData(stream_filter)
        self._selector.setCurrentIndex(index)

    def _build_layout(self) -> None:
        bar = QHBoxLayout()
        legend = QLabel("stderr aparece em vermelho")
        legend.setProperty("role", "secondary")
        bar.addWidget(QLabel("Exibir"))
        bar.addWidget(self._selector)
        bar.addStretch(1)
        bar.addWidget(legend)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(bar)
        layout.addWidget(self._editor, 1)

    def _on_filter_changed(self, index: int) -> None:
        self._filter = StreamFilter(self._selector.itemData(index))
        self._editor.clear()
        for stream, chunk in self._chunks:
            if self._accepts(stream):
                self._write(stream, chunk)

    def _accepts(self, stream: OutputStream) -> bool:
        return self._filter is StreamFilter.ALL or self._filter.value == stream.value

    def _write(self, stream: OutputStream, chunk: str) -> None:
        scrollbar = self._editor.verticalScrollBar()
        follow = scrollbar.value() >= scrollbar.maximum() - 4
        cursor = QTextCursor(self._editor.document())
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.insertText(chunk, self._formats[stream])
        if follow:
            scrollbar.setValue(scrollbar.maximum())

    @staticmethod
    def _format(color: str) -> QTextCharFormat:
        text_format = QTextCharFormat()
        text_format.setForeground(QColor(color))
        return text_format

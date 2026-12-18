from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from atrox.domain.entities import ExecutionRecord
from atrox.presentation.gui.presenters.execution_result import result_rows, result_summary
from atrox.presentation.gui.theme import level_color
from atrox.presentation.gui.widgets.key_value_view import KeyValueView


class ResultView(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._summary = QLabel()
        self._summary.setWordWrap(True)
        self._fields = KeyValueView()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(self._summary)
        layout.addWidget(self._fields)

    def show_record(self, record: ExecutionRecord) -> None:
        text, level = result_summary(record)
        self._summary.setText(text)
        self._summary.setStyleSheet(f"color: {level_color(level)};")
        self._fields.set_rows(result_rows(record))

    def show_message(self, text: str) -> None:
        self._summary.setText(text)
        self._summary.setStyleSheet("")
        self._fields.set_rows([])

    def summary_text(self) -> str:
        return self._summary.text()

    def field_values(self) -> dict[str, str]:
        return self._fields.values()

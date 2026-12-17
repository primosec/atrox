from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFormLayout, QLabel, QLineEdit, QWidget

from atrox.presentation.gui.presenters.key_value import KeyValue
from atrox.presentation.gui.theme import level_color, monospace_font


class KeyValueView(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._form = QFormLayout(self)
        self._form.setContentsMargins(0, 0, 0, 0)
        self._form.setHorizontalSpacing(16)
        self._form.setVerticalSpacing(8)
        self._form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self._form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)

    def set_rows(self, rows: Sequence[KeyValue]) -> None:
        while self._form.rowCount():
            self._form.removeRow(0)
        for row in rows:
            self._form.addRow(self._caption(row.label), self._value(row))

    def values(self) -> dict[str, str]:
        result: dict[str, str] = {}
        for index in range(self._form.rowCount()):
            label_item = self._form.itemAt(index, QFormLayout.ItemRole.LabelRole)
            value_item = self._form.itemAt(index, QFormLayout.ItemRole.FieldRole)
            label = label_item.widget() if label_item else None
            value = value_item.widget() if value_item else None
            if isinstance(label, QLabel) and isinstance(value, (QLabel, QLineEdit)):
                result[label.text()] = value.text()
        return result

    @staticmethod
    def _caption(text: str) -> QLabel:
        label = QLabel(text)
        label.setProperty("role", "secondary")
        return label

    @staticmethod
    def _value(row: KeyValue) -> QWidget:
        widget = KeyValueView._monospace_value(row) if row.monospace else KeyValueView._text_value(row)
        if row.level is not None:
            widget.setStyleSheet(f"color: {level_color(row.level)};")
        return widget

    @staticmethod
    def _text_value(row: KeyValue) -> QLabel:
        label = QLabel(row.value)
        label.setWordWrap(True)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        return label

    @staticmethod
    def _monospace_value(row: KeyValue) -> QLineEdit:
        field = QLineEdit(row.value)
        field.setObjectName("ValueField")
        field.setReadOnly(True)
        field.setFont(monospace_font())
        field.setToolTip(row.value)
        field.setCursorPosition(0)
        return field

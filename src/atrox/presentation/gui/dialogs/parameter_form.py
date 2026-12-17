from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import QRegularExpression, Signal
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QWidget,
)

from atrox.domain.entities import ParameterKind, ToolParameter
from atrox.domain.entities.parameter import FALSE_VALUE, TRUE_VALUE
from atrox.presentation.gui.theme import monospace_font
from atrox.presentation.gui.widgets.style import make_button

INTEGER_PATTERN = r"-?[0-9]{0,18}"
NO_CHOICE = ""
ParameterValues = tuple[tuple[str, str], ...]


class ParameterForm(QWidget):
    changed = Signal()

    def __init__(self, parameters: Sequence[ToolParameter], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._readers: list[tuple[str, Callable[[], str]]] = []
        self._writers: dict[str, Callable[[str], None]] = {}
        self._inputs: dict[str, QWidget] = {}
        layout = QFormLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        for parameter in parameters:
            caption = QLabel(f"{parameter.display_label} *" if parameter.required else parameter.display_label)
            caption.setToolTip(parameter.description or parameter.name)
            layout.addRow(caption, self._field(parameter))

    def values(self) -> ParameterValues:
        collected = ((name, read()) for name, read in self._readers)
        return tuple((name, value) for name, value in collected if value)

    def set_values(self, values: ParameterValues) -> None:
        for name, value in values:
            writer = self._writers.get(name)
            if writer is not None:
                writer(value)

    def input_for(self, name: str) -> QWidget:
        return self._inputs[name]

    def _notify(self, *_: object) -> None:
        self.changed.emit()

    def _field(self, parameter: ToolParameter) -> QWidget:
        match parameter.kind:
            case ParameterKind.FLAG:
                return self._flag_field(parameter)
            case ParameterKind.CHOICE:
                return self._choice_field(parameter)
            case ParameterKind.FILE | ParameterKind.DIRECTORY:
                return self._path_field(parameter)
            case ParameterKind.INTEGER | ParameterKind.TEXT:
                return self._text_field(parameter)

    def _register(
        self,
        parameter: ToolParameter,
        widget: QWidget,
        reader: Callable[[], str],
        writer: Callable[[str], None],
    ) -> None:
        widget.setToolTip(parameter.description or parameter.name)
        self._inputs[parameter.name] = widget
        self._readers.append((parameter.name, reader))
        self._writers[parameter.name] = writer

    def _flag_field(self, parameter: ToolParameter) -> QWidget:
        checkbox = QCheckBox()
        checkbox.setChecked(parameter.default == TRUE_VALUE)
        checkbox.toggled.connect(self._notify)
        self._register(
            parameter,
            checkbox,
            lambda: TRUE_VALUE if checkbox.isChecked() else FALSE_VALUE,
            lambda value: checkbox.setChecked(value == TRUE_VALUE),
        )
        return checkbox

    def _choice_field(self, parameter: ToolParameter) -> QWidget:
        combo = QComboBox()
        if parameter.default is None and not parameter.required:
            combo.addItem("Não informar", NO_CHOICE)
        for choice in parameter.choices:
            combo.addItem(choice, choice)
        if parameter.default is not None:
            combo.setCurrentIndex(combo.findData(parameter.default))
        combo.currentIndexChanged.connect(self._notify)
        self._register(
            parameter,
            combo,
            lambda: str(combo.currentData() or NO_CHOICE),
            lambda value: _select_choice(combo, value),
        )
        return combo

    def _text_field(self, parameter: ToolParameter) -> QWidget:
        line = self._line_edit(parameter)
        if parameter.kind is ParameterKind.INTEGER:
            line.setValidator(QRegularExpressionValidator(QRegularExpression(INTEGER_PATTERN), line))
        self._register(parameter, line, line.text, line.setText)
        return line

    def _path_field(self, parameter: ToolParameter) -> QWidget:
        line = self._line_edit(parameter)
        line.setFont(monospace_font())
        container = QWidget()
        row = QHBoxLayout(container)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(line, 1)
        row.addWidget(make_button("Selecionar", lambda: self._browse(parameter, line)))
        self._register(parameter, line, line.text, line.setText)
        return container

    def _line_edit(self, parameter: ToolParameter) -> QLineEdit:
        line = QLineEdit()
        if parameter.default is not None:
            line.setPlaceholderText(f"Padrão: {parameter.default}")
        line.textChanged.connect(self._notify)
        return line

    def _browse(self, parameter: ToolParameter, target: QLineEdit) -> None:
        title = f"Selecionar {parameter.display_label}"
        if parameter.kind is ParameterKind.DIRECTORY:
            selected = QFileDialog.getExistingDirectory(self, title)
        else:
            selected, _ = QFileDialog.getOpenFileName(self, title)
        if selected:
            target.setText(selected)


def _select_choice(combo: QComboBox, value: str) -> None:
    index = combo.findData(value)
    if index >= 0:
        combo.setCurrentIndex(index)

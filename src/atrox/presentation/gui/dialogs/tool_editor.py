from __future__ import annotations

from collections.abc import Sequence
from pathlib import PurePath
from typing import cast

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QLineEdit,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from atrox.application.dto import ToolUpdate
from atrox.domain.entities import Category, Tool
from atrox.domain.value_objects import Language, RiskLevel
from atrox.presentation.gui.dialogs.forms import current_data, dialog_buttons, fill_combo, labelled_items, select_data
from atrox.presentation.gui.presenters.formatting import format_tags, parse_tags
from atrox.presentation.gui.presenters.labels import LANGUAGE_LABELS, RISK_LABELS
from atrox.presentation.gui.theme import Level
from atrox.presentation.gui.widgets.banner import Banner

ENTRYPOINT_NOTICE = (
    "Alterar o arquivo de entrada revoga o perfil de execução e o hash registrado. "
    "A ferramenta precisará ser revisada e reindexada antes de executar."
)


def category_items(categories: Sequence[Category]) -> list[tuple[str, object]]:
    return [(category.name, category.id) for category in categories if category.id is not None]


def parse_entrypoint(text: str) -> PurePath | None:
    cleaned = text.strip()
    return PurePath(cleaned) if cleaned else None


class ToolEditorDialog(QDialog):
    def __init__(self, tool: Tool, categories: Sequence[Category], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Editar metadados: {tool.name}")
        self.setMinimumWidth(560)
        self._name = QLineEdit(tool.name)
        self._description = QPlainTextEdit(tool.description)
        self._description.setFixedHeight(80)
        self._category = QComboBox()
        fill_combo(self._category, category_items(categories), none_label="Sem categoria")
        select_data(self._category, tool.category_id)
        self._language = QComboBox()
        fill_combo(self._language, labelled_items(LANGUAGE_LABELS))
        select_data(self._language, tool.language)
        self._entrypoint = QLineEdit(str(tool.entrypoint) if tool.entrypoint else "")
        self._entrypoint.setPlaceholderText("Caminho relativo à raiz da ferramenta, por exemplo main.py")
        self._version = QLineEdit(tool.version)
        self._risk = QComboBox()
        fill_combo(self._risk, labelled_items(RISK_LABELS))
        select_data(self._risk, tool.risk_level)
        self._tags = QLineEdit(format_tags(tool.tags))
        self._tags.setPlaceholderText("Separadas por vírgula")
        self._notes = QPlainTextEdit(tool.notes)
        self._notes.setFixedHeight(90)
        self._enabled = QCheckBox("Ferramenta ativa")
        self._enabled.setChecked(tool.enabled)
        buttons, accept = dialog_buttons("Salvar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self._name.textChanged.connect(lambda text: accept.setEnabled(bool(text.strip())))
        layout = QVBoxLayout(self)
        layout.addLayout(self._form())
        layout.addWidget(Banner(ENTRYPOINT_NOTICE, Level.WARNING))
        layout.addWidget(buttons)

    def update_request(self) -> ToolUpdate:
        return ToolUpdate(
            name=self._name.text().strip(),
            description=self._description.toPlainText().strip(),
            category_id=cast("int | None", current_data(self._category)),
            language=cast("Language", current_data(self._language)),
            entrypoint=parse_entrypoint(self._entrypoint.text()),
            version=self._version.text().strip(),
            risk_level=cast("RiskLevel", current_data(self._risk)),
            notes=self._notes.toPlainText(),
            tags=parse_tags(self._tags.text()),
            enabled=self._enabled.isChecked(),
        )

    def _form(self) -> QFormLayout:
        form = QFormLayout()
        form.addRow("Nome", self._name)
        form.addRow("Descrição", self._description)
        form.addRow("Categoria", self._category)
        form.addRow("Linguagem", self._language)
        form.addRow("Arquivo de entrada", self._entrypoint)
        form.addRow("Versão", self._version)
        form.addRow("Risco estimado", self._risk)
        form.addRow("Tags", self._tags)
        form.addRow("Observações", self._notes)
        form.addRow("", self._enabled)
        return form

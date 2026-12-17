from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import cast

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from atrox.application.dto import ManualToolRegistration
from atrox.domain.entities import Category
from atrox.domain.value_objects import Language
from atrox.presentation.gui.dialogs.forms import current_data, dialog_buttons, fill_combo, labelled_items, select_data
from atrox.presentation.gui.dialogs.tool_editor import category_items, parse_entrypoint
from atrox.presentation.gui.presenters.formatting import parse_tags
from atrox.presentation.gui.presenters.labels import LANGUAGE_LABELS
from atrox.presentation.gui.theme import Level
from atrox.presentation.gui.widgets.banner import Banner
from atrox.presentation.gui.widgets.style import make_button

REGISTRATION_NOTICE = (
    "O cadastro registra apenas metadados. Nenhum arquivo é executado, importado ou alterado. "
    "Para executar, associe um perfil depois de revisar a ferramenta."
)


class ManualToolDialog(QDialog):
    def __init__(self, categories: Sequence[Category], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Cadastrar ferramenta manualmente")
        self.setMinimumWidth(600)
        self._name = QLineEdit()
        self._root = QLineEdit()
        self._root.setPlaceholderText("Diretório raiz da ferramenta")
        self._entrypoint = QLineEdit()
        self._entrypoint.setPlaceholderText("Relativo à raiz, por exemplo main.py")
        self._language = QComboBox()
        fill_combo(self._language, labelled_items(LANGUAGE_LABELS))
        select_data(self._language, Language.UNKNOWN)
        self._category = QComboBox()
        fill_combo(self._category, category_items(categories), none_label="Sem categoria")
        self._description = QPlainTextEdit()
        self._description.setFixedHeight(80)
        self._tags = QLineEdit()
        self._tags.setPlaceholderText("Separadas por vírgula")
        buttons, self._accept_button = dialog_buttons("Cadastrar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self._name.textChanged.connect(self._update_state)
        self._root.textChanged.connect(self._update_state)
        layout = QVBoxLayout(self)
        layout.addWidget(Banner(REGISTRATION_NOTICE, Level.ACCENT))
        layout.addLayout(self._form())
        layout.addWidget(buttons)
        self._update_state()

    @property
    def accept_button(self) -> QPushButton:
        return self._accept_button

    def registration(self) -> ManualToolRegistration:
        return ManualToolRegistration(
            name=self._name.text().strip(),
            root_path=Path(self._root.text().strip()).expanduser(),
            entrypoint=parse_entrypoint(self._entrypoint.text()),
            language=cast("Language", current_data(self._language)),
            category_id=cast("int | None", current_data(self._category)),
            description=self._description.toPlainText().strip(),
            tags=parse_tags(self._tags.text()),
        )

    def _form(self) -> QFormLayout:
        root_row = QHBoxLayout()
        root_row.addWidget(self._root, 1)
        root_row.addWidget(make_button("Selecionar", self._choose_root))
        form = QFormLayout()
        form.addRow("Nome", self._name)
        form.addRow("Diretório", root_row)
        form.addRow("Arquivo de entrada", self._entrypoint)
        form.addRow("Linguagem", self._language)
        form.addRow("Categoria", self._category)
        form.addRow("Descrição", self._description)
        form.addRow("Tags", self._tags)
        return form

    def _choose_root(self) -> None:
        directory = QFileDialog.getExistingDirectory(self, "Selecionar diretório da ferramenta")
        if directory:
            self._root.setText(directory)

    def _update_state(self) -> None:
        root = self._root.text().strip()
        ready = bool(self._name.text().strip()) and bool(root) and Path(root).expanduser().is_absolute()
        self._accept_button.setEnabled(ready)

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

from PySide6.QtWidgets import QComboBox, QDialog, QFormLayout, QLineEdit, QPlainTextEdit, QVBoxLayout, QWidget

from atrox.domain.value_objects import LabPurpose
from atrox.presentation.gui.dialogs.forms import current_data, dialog_buttons, fill_combo, labelled_items
from atrox.presentation.gui.presenters.labels import PURPOSE_LABELS
from atrox.presentation.gui.theme import Level
from atrox.presentation.gui.widgets.banner import Banner

LAB_NOTICE = (
    "O cadastro apenas associa um nome e uma finalidade a uma VM existente no libvirt. "
    "A configuração da VM não é alterada. Para análise de malware, use rede isolada ou desativada, "
    "sem pastas ou clipboard compartilhados, e mantenha um snapshot limpo."
)


@dataclass(frozen=True, slots=True)
class LabDraft:
    name: str
    purpose: LabPurpose
    domain_name: str
    clean_snapshot: str
    notes: str
    connection_uri: str


class LabEditorDialog(QDialog):
    def __init__(self, machines: Sequence[str], default_uri: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Cadastrar laboratório")
        self.setMinimumWidth(560)
        self._name = QLineEdit()
        self._purpose = QComboBox()
        fill_combo(self._purpose, labelled_items(PURPOSE_LABELS))
        self._domain = QComboBox()
        self._domain.setEditable(True)
        self._domain.addItems(list(machines))
        self._domain.setCurrentText("")
        self._snapshot = QLineEdit()
        self._snapshot.setPlaceholderText("Nome do snapshot limpo, se existir")
        self._uri = QLineEdit(default_uri)
        self._notes = QPlainTextEdit()
        self._notes.setFixedHeight(80)
        buttons, accept = dialog_buttons("Cadastrar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self._accept = accept
        self._name.textChanged.connect(self._update_state)
        self._domain.currentTextChanged.connect(self._update_state)
        form = QFormLayout()
        form.addRow("Nome", self._name)
        form.addRow("Finalidade", self._purpose)
        form.addRow("VM (domínio libvirt)", self._domain)
        form.addRow("Snapshot limpo", self._snapshot)
        form.addRow("Conexão libvirt", self._uri)
        form.addRow("Observações", self._notes)
        layout = QVBoxLayout(self)
        layout.addWidget(Banner(LAB_NOTICE, Level.ACCENT))
        layout.addLayout(form)
        layout.addWidget(buttons)
        self._update_state()

    def draft(self) -> LabDraft:
        return LabDraft(
            name=self._name.text().strip(),
            purpose=cast("LabPurpose", current_data(self._purpose)),
            domain_name=self._domain.currentText().strip(),
            clean_snapshot=self._snapshot.text().strip(),
            notes=self._notes.toPlainText(),
            connection_uri=self._uri.text().strip(),
        )

    def _update_state(self) -> None:
        self._accept.setEnabled(bool(self._name.text().strip()) and bool(self._domain.currentText().strip()))

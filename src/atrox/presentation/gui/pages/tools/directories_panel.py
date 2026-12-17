from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QWidget

from atrox.domain.entities import WatchedDirectory
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.dialogs.confirm import ask_confirmation
from atrox.presentation.gui.models.misc_columns import DIRECTORY_COLUMNS
from atrox.presentation.gui.widgets.card import Card
from atrox.presentation.gui.widgets.record_table import RecordTable
from atrox.presentation.gui.widgets.style import ButtonVariant, make_button

SCANNER_NOTICE = (
    "O scanner apenas lê metadados e calcula hashes. Nenhum arquivo é executado, importado ou alterado, "
    "e links simbólicos não são seguidos por padrão."
)


class DirectoriesPanel(Card):
    def __init__(self, context: GuiContext, parent: QWidget | None = None) -> None:
        super().__init__("Diretórios monitorados", parent)
        self._context = context
        self._table: RecordTable[WatchedDirectory] = RecordTable(DIRECTORY_COLUMNS, key=lambda item: item.id)
        notice = QLabel(SCANNER_NOTICE)
        notice.setProperty("role", "secondary")
        notice.setWordWrap(True)
        self._remove = make_button("Remover", self._remove_selected, variant=ButtonVariant.DANGER)
        self._table.selection_changed.connect(self._update_state)
        buttons = QHBoxLayout()
        buttons.addWidget(make_button("Adicionar diretório", self._add, variant=ButtonVariant.PRIMARY))
        buttons.addStretch(1)
        buttons.addWidget(self._remove)
        self.add_widget(notice)
        self.add_widget(self._table, 1)
        self.body.addLayout(buttons)
        self._update_state()

    def refresh(self) -> None:
        self._context.tasks.run(self._context.container.scanner.directories, on_success=self._table.set_records)

    def _add(self) -> None:
        selected = QFileDialog.getExistingDirectory(self, "Selecionar diretório de ferramentas")
        if not selected:
            return
        path = Path(selected)
        self._context.tasks.run(
            lambda: self._context.container.scanner.add_directory(path),
            on_success=lambda _: self.refresh(),
        )

    def _remove_selected(self) -> None:
        directory = self._table.selected_record()
        if directory is None or directory.id is None:
            return
        confirmed = ask_confirmation(
            self,
            "Remover diretório",
            f"Deixar de monitorar {directory.path}? As ferramentas já catalogadas permanecem no catálogo.",
            confirm_text="Remover",
            destructive=True,
        )
        if not confirmed:
            return
        directory_id = directory.id
        self._context.tasks.run(
            lambda: self._context.container.scanner.remove_directory(directory_id),
            on_success=lambda _: self.refresh(),
        )

    def _update_state(self) -> None:
        self._remove.setEnabled(self._table.selected_record() is not None)

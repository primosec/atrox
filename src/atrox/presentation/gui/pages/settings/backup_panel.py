from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QGridLayout, QLabel, QWidget

from atrox.application.dto import BackupResult
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.dialogs.confirm import ask_typed_confirmation
from atrox.presentation.gui.feedback import show_info, show_warning
from atrox.presentation.gui.presenters.formatting import format_datetime
from atrox.presentation.gui.widgets.card import Card
from atrox.presentation.gui.widgets.style import ButtonVariant, make_button

RESTORE_PHRASE = "RESTAURAR"
RESTORE_MESSAGE = (
    "O banco atual será substituído pelo backup selecionado. Uma cópia do banco atual é preservada antes da "
    "restauração. O backup precisa ter sido criado com a senha atual."
)
BACKUP_FILTER = "Backup ATROX (*.db)"


class BackupPanel(Card):
    def __init__(self, context: GuiContext, parent: QWidget | None = None) -> None:
        super().__init__("Backups", parent)
        self._context = context
        self._last_backup = QLabel("Último backup: verificando")
        self._last_backup.setProperty("role", "secondary")
        grid = QGridLayout()
        grid.addWidget(make_button("Criar backup", self._create, variant=ButtonVariant.PRIMARY), 0, 0)
        grid.addWidget(make_button("Verificar backup", self._verify), 0, 1)
        grid.addWidget(make_button("Exportar catálogo", self._export_catalog), 0, 2)
        grid.addWidget(make_button("Restaurar backup", self._restore, variant=ButtonVariant.DANGER), 0, 3)
        self.add_widget(self._last_backup)
        self.body.addLayout(grid)

    def refresh(self) -> None:
        self._context.tasks.run(self._context.container.backups.last_backup_at, on_success=self._show_last_backup)

    def _show_last_backup(self, value: datetime | None) -> None:
        self._last_backup.setText(f"Último backup: {format_datetime(value)}")

    def _create(self) -> None:
        self._context.tasks.run(self._context.container.backups.create, on_success=self._backup_created)

    def _backup_created(self, result: BackupResult) -> None:
        state = "criptografado" if result.encrypted else "sem criptografia"
        show_info(self, "Backup criado", f"Backup {state} criado em {result.path}")
        self.refresh()

    def _verify(self) -> None:
        source = self._pick_backup("Selecionar backup para verificar")
        if source is None:
            return
        self._context.tasks.run(
            lambda: self._context.container.backups.verify(source),
            on_success=lambda valid: self._report_verification(source, valid),
        )

    def _report_verification(self, source: Path, valid: bool) -> None:
        if valid:
            show_info(self, "Backup íntegro", f"{source.name} passou na verificação de integridade.")
            return
        show_warning(self, "Backup inválido", f"{source.name} está corrompido ou foi criado com outra senha.")

    def _restore(self) -> None:
        source = self._pick_backup("Selecionar backup para restaurar")
        if source is None:
            return
        if not ask_typed_confirmation(self, "Restaurar backup", RESTORE_MESSAGE, RESTORE_PHRASE):
            return
        self._context.tasks.run(
            lambda: self._context.container.backups.restore(source, confirmed=True),
            on_success=lambda _: self._restored(source),
        )

    def _restored(self, source: Path) -> None:
        show_info(self, "Backup restaurado", f"O banco foi restaurado a partir de {source.name}.")
        self._context.events.data_changed.emit()
        self.refresh()

    def _export_catalog(self) -> None:
        self._context.tasks.run(
            self._context.container.backups.export_catalog,
            on_success=lambda path: show_info(self, "Catálogo exportado", f"Catálogo exportado sem segredos em {path}"),
        )

    def _pick_backup(self, title: str) -> Path | None:
        directory = str(self._context.container.paths.backups_dir)
        selected, _ = QFileDialog.getOpenFileName(self, title, directory, BACKUP_FILTER)
        return Path(selected) if selected else None

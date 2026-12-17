from __future__ import annotations

from dataclasses import replace
from typing import cast

from PySide6.QtWidgets import QComboBox, QDialog, QLabel, QVBoxLayout, QWidget

from atrox.application.settings import AppSettings, LogLevel
from atrox.domain.ports import DatabaseInfo
from atrox.domain.value_objects import DatabaseEncryption
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.dialogs.change_password import ChangePasswordDialog
from atrox.presentation.gui.feedback import show_info
from atrox.presentation.gui.pages.settings.backup_panel import BackupPanel
from atrox.presentation.gui.pages.settings.form_widgets import form_group, hint, spin_box
from atrox.presentation.gui.theme import Level, level_color
from atrox.presentation.gui.widgets.style import make_button

MEBIBYTE = 1_024 * 1_024
LOG_LEVELS: tuple[LogLevel, ...] = ("DEBUG", "INFO", "WARNING", "ERROR")


class SecurityTab(QWidget):
    def __init__(self, context: GuiContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._context = context
        self._idle_minutes = spin_box(0, 1_440, "min")
        self._free_attempts = spin_box(1, 20, "tentativas")
        self._lockout_base = spin_box(1, 86_400, "s")
        self._lockout_max = spin_box(1, 86_400, "s")
        self._log_level = QComboBox()
        self._log_level.addItems(list(LOG_LEVELS))
        self._log_size = spin_box(1, 512, "MiB")
        self._log_files = spin_box(1, 100, "arquivos")
        self._encryption = QLabel("Verificando")
        self._encryption.setWordWrap(True)
        self._backups = BackupPanel(context)
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        for group in (self._access_group(), self._session_group(), self._encryption_group(), self._logs_group()):
            layout.addWidget(group)
        layout.addWidget(self._backups)
        layout.addStretch(1)

    def refresh(self) -> None:
        self._backups.refresh()
        session = self._context.container.session

        def load_info() -> DatabaseInfo:
            return session.database.info()

        self._context.tasks.run(load_info, on_success=self.show_encryption)

    def show_encryption(self, info: DatabaseInfo) -> None:
        encrypted = info.encryption is DatabaseEncryption.SQLCIPHER
        text = (
            "Banco criptografado com SQLCipher. Chave derivada da senha por Argon2id."
            if encrypted
            else "Banco sem criptografia: SQLCipher indisponível quando o cofre foi criado."
        )
        self._encryption.setText(text)
        self._encryption.setStyleSheet(f"color: {level_color(Level.SUCCESS if encrypted else Level.WARNING)};")

    def load(self, settings: AppSettings) -> None:
        security = settings.security
        self._idle_minutes.setValue(security.idle_lock_minutes)
        self._free_attempts.setValue(security.free_attempts)
        self._lockout_base.setValue(security.lockout_base_seconds)
        self._lockout_max.setValue(security.lockout_max_seconds)
        self._log_level.setCurrentText(settings.logging.level)
        self._log_size.setValue(max(settings.logging.max_bytes // MEBIBYTE, 1))
        self._log_files.setValue(settings.logging.backup_count)

    def apply(self, settings: AppSettings) -> AppSettings:
        security = replace(
            settings.security,
            idle_lock_minutes=self._idle_minutes.value(),
            free_attempts=self._free_attempts.value(),
            lockout_base_seconds=self._lockout_base.value(),
            lockout_max_seconds=self._lockout_max.value(),
        )
        logging = replace(
            settings.logging,
            level=cast("LogLevel", self._log_level.currentText()),
            max_bytes=self._log_size.value() * MEBIBYTE,
            backup_count=self._log_files.value(),
        )
        return replace(settings, security=security, logging=logging)

    def _access_group(self) -> QWidget:
        group, form = form_group("Senha e tentativas de acesso")
        form.addRow(make_button("Alterar senha", self._change_password))
        form.addRow("Tentativas livres", self._free_attempts)
        form.addRow("Bloqueio inicial", self._lockout_base)
        form.addRow("Bloqueio máximo", self._lockout_max)
        form.addRow(hint("Após as tentativas livres, o bloqueio dobra a cada falha até o máximo. Nunca é permanente."))
        return group

    def _session_group(self) -> QWidget:
        group, form = form_group("Sessão")
        form.addRow("Bloqueio por inatividade", self._idle_minutes)
        form.addRow(
            hint("Use 0 para desativar. Tarefas em execução continuam rodando enquanto a sessão está bloqueada.")
        )
        return group

    def _encryption_group(self) -> QWidget:
        group, form = form_group("Criptografia")
        form.addRow(self._encryption)
        return group

    def _logs_group(self) -> QWidget:
        group, form = form_group("Política de logs")
        form.addRow("Nível", self._log_level)
        form.addRow("Tamanho máximo por arquivo", self._log_size)
        form.addRow("Arquivos mantidos", self._log_files)
        form.addRow(hint("Segredos são redigidos antes da gravação. Alterações valem após reiniciar o ATROX."))
        return group

    def _change_password(self) -> None:
        dialog = ChangePasswordDialog(self._context, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            show_info(self, "Senha alterada", "A senha foi alterada e o banco foi recriptografado com a nova chave.")

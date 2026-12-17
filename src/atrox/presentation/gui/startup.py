from __future__ import annotations

from PySide6.QtWidgets import QDialog

from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.dialogs.login import LoginDialog
from atrox.presentation.gui.dialogs.setup import SetupDialog


class StartupFlow:
    def __init__(self, context: GuiContext) -> None:
        self._context = context

    def create_dialog(self) -> QDialog:
        if self._context.container.auth.is_initialized:
            return LoginDialog(self._context)
        return SetupDialog(self._context)

    def authenticate(self) -> bool:
        return self.create_dialog().exec() == QDialog.DialogCode.Accepted

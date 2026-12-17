from __future__ import annotations

from PySide6.QtWidgets import QDialog, QLabel, QLineEdit, QMessageBox, QVBoxLayout, QWidget

from atrox.presentation.gui.dialogs.forms import dialog_buttons


def ask_confirmation(
    parent: QWidget | None,
    title: str,
    message: str,
    *,
    confirm_text: str = "Confirmar",
    destructive: bool = False,
) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(message)
    box.setIcon(QMessageBox.Icon.Warning if destructive else QMessageBox.Icon.Question)
    confirm = box.addButton(confirm_text, QMessageBox.ButtonRole.AcceptRole)
    cancel = box.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(cancel)
    box.exec()
    return box.clickedButton() is confirm


class TypedConfirmationDialog(QDialog):
    def __init__(self, title: str, message: str, phrase: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(480)
        self._phrase = phrase
        description = QLabel(message)
        description.setWordWrap(True)
        instruction = QLabel(f"Digite {phrase} para confirmar.")
        instruction.setProperty("role", "secondary")
        self._input = QLineEdit()
        self._input.setPlaceholderText(phrase)
        buttons, self._accept = dialog_buttons("Confirmar")
        self._accept.setEnabled(False)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self._input.textChanged.connect(self._update_state)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        for widget in (description, instruction, self._input, buttons):
            layout.addWidget(widget)

    @property
    def confirmed(self) -> bool:
        return self._input.text() == self._phrase

    def _update_state(self) -> None:
        self._accept.setEnabled(self.confirmed)


def ask_typed_confirmation(parent: QWidget | None, title: str, message: str, phrase: str) -> bool:
    dialog = TypedConfirmationDialog(title, message, phrase, parent)
    return dialog.exec() == QDialog.DialogCode.Accepted and dialog.confirmed

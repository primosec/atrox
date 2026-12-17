from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtWidgets import QComboBox, QDialog, QLabel, QVBoxLayout, QWidget

from atrox.presentation.gui.dialogs.forms import dialog_buttons


class ChoiceDialog(QDialog):
    def __init__(
        self,
        title: str,
        message: str,
        choices: Sequence[str],
        *,
        accept_text: str = "Selecionar",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(440)
        text = QLabel(message)
        text.setWordWrap(True)
        self._choices = QComboBox()
        self._choices.addItems(list(choices))
        buttons, accept = dialog_buttons(accept_text)
        accept.setEnabled(bool(choices))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        for widget in (text, self._choices, buttons):
            layout.addWidget(widget)

    @property
    def selected(self) -> str:
        return self._choices.currentText()


def ask_choice(parent: QWidget | None, title: str, message: str, choices: Sequence[str]) -> str | None:
    dialog = ChoiceDialog(title, message, choices, parent=parent)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    return dialog.selected

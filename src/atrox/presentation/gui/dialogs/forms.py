from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TypeVar

from PySide6.QtWidgets import QComboBox, QDialogButtonBox, QPushButton

from atrox.presentation.gui.widgets.style import ButtonVariant, set_dynamic_property

E = TypeVar("E")


def labelled_items(labels: Mapping[E, str]) -> list[tuple[str, E]]:
    return [(label, value) for value, label in labels.items()]


def fill_combo(combo: QComboBox, items: Sequence[tuple[str, object]], *, none_label: str | None = None) -> None:
    combo.clear()
    if none_label is not None:
        combo.addItem(none_label, None)
    for label, value in items:
        combo.addItem(label, value)


def select_data(combo: QComboBox, value: object) -> None:
    for index in range(combo.count()):
        if combo.itemData(index) == value:
            combo.setCurrentIndex(index)
            return


def current_data(combo: QComboBox) -> object:
    return combo.currentData()


def dialog_buttons(accept_text: str, reject_text: str = "Cancelar") -> tuple[QDialogButtonBox, QPushButton]:
    box = QDialogButtonBox()
    accept = box.addButton(accept_text, QDialogButtonBox.ButtonRole.AcceptRole)
    box.addButton(reject_text, QDialogButtonBox.ButtonRole.RejectRole)
    set_dynamic_property(accept, "variant", ButtonVariant.PRIMARY.value)
    accept.setDefault(True)
    return box, accept

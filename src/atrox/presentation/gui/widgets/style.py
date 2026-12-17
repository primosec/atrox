from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum

from PySide6.QtWidgets import QPushButton, QScrollArea, QWidget

from atrox.presentation.gui.theme import Level


class ButtonVariant(StrEnum):
    DEFAULT = "default"
    PRIMARY = "primary"
    DANGER = "danger"


def set_dynamic_property(widget: QWidget, name: str, value: str) -> None:
    widget.setProperty(name, value)
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


def set_level(widget: QWidget, level: Level) -> None:
    set_dynamic_property(widget, "level", level.value)


def make_button(
    text: str,
    on_click: Callable[[], None] | None = None,
    *,
    variant: ButtonVariant = ButtonVariant.DEFAULT,
    tooltip: str = "",
) -> QPushButton:
    button = QPushButton(text)
    button.setProperty("variant", variant.value)
    if tooltip:
        button.setToolTip(tooltip)
    if on_click is not None:
        button.clicked.connect(without_arguments(on_click))
    return button


def without_arguments(callback: Callable[[], None]) -> Callable[[], None]:
    def invoke() -> None:
        callback()

    return invoke


def scrollable(content: QWidget) -> QScrollArea:
    content.setObjectName("ScrollContent")
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(content)
    return area

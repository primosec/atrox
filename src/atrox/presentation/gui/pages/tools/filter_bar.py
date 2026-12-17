from __future__ import annotations

from collections.abc import Sequence
from typing import cast

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QLineEdit, QWidget

from atrox.domain.entities import Category
from atrox.domain.value_objects import Language, RiskLevel
from atrox.presentation.gui.dialogs.forms import current_data, fill_combo, labelled_items, select_data
from atrox.presentation.gui.presenters.labels import LANGUAGE_LABELS, RISK_LABELS
from atrox.presentation.gui.presenters.tool_filter import ToolFilter
from atrox.presentation.gui.widgets.style import make_button


class ToolFilterBar(QWidget):
    changed = Signal()

    def __init__(self, *, show_category: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._text = QLineEdit()
        self._text.setPlaceholderText("Filtrar por nome, descrição, tag ou caminho")
        self._text.setClearButtonEnabled(True)
        self._category = QComboBox()
        fill_combo(self._category, [], none_label="Todas as categorias")
        self._category.setVisible(show_category)
        self._language = QComboBox()
        fill_combo(self._language, labelled_items(LANGUAGE_LABELS), none_label="Todas as linguagens")
        self._risk = QComboBox()
        fill_combo(self._risk, labelled_items(RISK_LABELS), none_label="Todos os riscos")
        self._tag = QComboBox()
        fill_combo(self._tag, [], none_label="Todas as tags")
        self._favorites = QCheckBox("Somente favoritos")
        self._text.textChanged.connect(self.changed)
        for combo in (self._category, self._language, self._risk, self._tag):
            combo.currentIndexChanged.connect(self.changed)
        self._favorites.toggled.connect(self.changed)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(self._text, 2)
        for widget in (self._category, self._language, self._risk, self._tag, self._favorites):
            layout.addWidget(widget)
        layout.addWidget(make_button("Limpar filtros", self.reset))

    def set_options(self, categories: Sequence[Category], tags: Sequence[str]) -> None:
        self._repopulate(
            self._category,
            [(category.name, category.id) for category in categories if category.id is not None],
            "Todas as categorias",
        )
        self._repopulate(self._tag, [(tag, tag) for tag in tags], "Todas as tags")

    def set_text(self, text: str) -> None:
        self._text.setText(text)

    def reset(self) -> None:
        self.blockSignals(True)
        self._text.clear()
        for combo in (self._category, self._language, self._risk, self._tag):
            combo.setCurrentIndex(0)
        self._favorites.setChecked(False)
        self.blockSignals(False)
        self.changed.emit()

    def build_filter(self) -> ToolFilter:
        category_id = cast("int | None", current_data(self._category))
        return ToolFilter(
            text=self._text.text(),
            category_ids=frozenset({category_id}) if category_id is not None else frozenset(),
            language=cast("Language | None", current_data(self._language)),
            risk=cast("RiskLevel | None", current_data(self._risk)),
            tag=cast("str | None", current_data(self._tag)),
            favorites_only=self._favorites.isChecked(),
        )

    @staticmethod
    def _repopulate(combo: QComboBox, items: list[tuple[str, object]], none_label: str) -> None:
        selected = current_data(combo)
        combo.blockSignals(True)
        fill_combo(combo, items, none_label=none_label)
        select_data(combo, selected)
        combo.blockSignals(False)

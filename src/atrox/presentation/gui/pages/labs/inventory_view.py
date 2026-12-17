from __future__ import annotations

from collections.abc import Sequence
from typing import Generic, TypeVar

from PySide6.QtWidgets import QStackedWidget, QWidget

from atrox.presentation.gui.models import Column
from atrox.presentation.gui.widgets.empty_state import EmptyState
from atrox.presentation.gui.widgets.record_table import RecordTable

T = TypeVar("T")


class InventoryView(QStackedWidget, Generic[T]):
    def __init__(self, columns: Sequence[Column[T]], empty_title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._empty_title = empty_title
        self._table: RecordTable[T] = RecordTable(columns)
        self._empty = EmptyState(empty_title)
        self.addWidget(self._table)
        self.addWidget(self._empty)

    @property
    def table(self) -> RecordTable[T]:
        return self._table

    def show_records(self, records: Sequence[T]) -> None:
        self._table.set_records(records)
        if records:
            self.setCurrentWidget(self._table)
            return
        self._empty.set_message(self._empty_title, "Nenhum item encontrado na conexão configurada.")
        self.setCurrentWidget(self._empty)

    def show_unavailable(self, reason: str) -> None:
        self._table.set_records(())
        self._empty.set_message("Inventário indisponível", reason)
        self.setCurrentWidget(self._empty)

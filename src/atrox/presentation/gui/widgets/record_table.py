from __future__ import annotations

from collections.abc import Callable, Hashable, Sequence
from typing import Generic, TypeVar

from PySide6.QtCore import QModelIndex, Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableView, QWidget

from atrox.presentation.gui.models import Column, RecordSortProxy, RecordTableModel

T = TypeVar("T")
MAX_INITIAL_COLUMN_WIDTH = 360


class RecordTable(QTableView, Generic[T]):
    selection_changed = Signal()
    record_activated = Signal(object)

    def __init__(
        self,
        columns: Sequence[Column[T]],
        *,
        key: Callable[[T], Hashable] | None = None,
        proxy: RecordSortProxy | None = None,
        sort_column: int = 0,
        descending: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._key = key
        self._source: RecordTableModel[T] = RecordTableModel(columns, self)
        self._proxy = proxy or RecordSortProxy()
        self._proxy.setParent(self)
        self._proxy.setSourceModel(self._source)
        self._sized = False
        self.setModel(self._proxy)
        self._configure_view()
        order = Qt.SortOrder.DescendingOrder if descending else Qt.SortOrder.AscendingOrder
        self.sortByColumn(sort_column, order)
        self.resizeColumnsToContents()
        self.selectionModel().selectionChanged.connect(self._emit_selection_changed)
        self.doubleClicked.connect(self._emit_activated)

    @property
    def source_model(self) -> RecordTableModel[T]:
        return self._source

    @property
    def proxy(self) -> RecordSortProxy:
        return self._proxy

    def set_records(self, records: Sequence[T]) -> None:
        previous = self.selected_record()
        self._source.set_records(records)
        if not self._sized and records:
            self._fit_columns()
        if previous is not None and self._key is not None:
            self.select_where(self._key(previous))
        self.selection_changed.emit()

    def visible_count(self) -> int:
        return self._proxy.rowCount()

    def selected_record(self) -> T | None:
        rows = self.selectionModel().selectedRows()
        if not rows:
            return None
        return self._record_for(rows[0])

    def select_where(self, key: Hashable) -> bool:
        if self._key is None:
            return False
        for row in range(self._proxy.rowCount()):
            index = self._proxy.index(row, 0)
            if self._key(self._record_for(index)) == key:
                self.selectRow(row)
                return True
        return False

    def _record_for(self, proxy_index: QModelIndex) -> T:
        return self._source.record_at(self._proxy.mapToSource(proxy_index).row())

    def _configure_view(self) -> None:
        self.setSortingEnabled(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(30)
        header = self.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setHighlightSections(False)

    def _fit_columns(self) -> None:
        self.resizeColumnsToContents()
        for column in range(self._source.columnCount()):
            if self.columnWidth(column) > MAX_INITIAL_COLUMN_WIDTH:
                self.setColumnWidth(column, MAX_INITIAL_COLUMN_WIDTH)
        self._sized = True

    def _emit_selection_changed(self) -> None:
        self.selection_changed.emit()

    def _emit_activated(self, index: QModelIndex) -> None:
        self.record_activated.emit(self._record_for(index))

from __future__ import annotations

import sys

from PySide6.QtCore import QModelIndex, QObject, QPersistentModelIndex

from atrox.presentation.gui.models.record_table_model import RECORD_ROLE
from atrox.presentation.gui.models.sort_proxy import RecordSortProxy
from atrox.presentation.gui.presenters.tool_filter import ToolFilter
from atrox.presentation.gui.presenters.tool_rows import ToolRow

if sys.version_info >= (3, 12):
    from typing import override
else:
    from typing_extensions import override


class ToolFilterProxy(RecordSortProxy):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._filter = ToolFilter()

    @property
    def current_filter(self) -> ToolFilter:
        return self._filter

    def set_filter(self, tool_filter: ToolFilter) -> None:
        self.beginFilterChange()
        self._filter = tool_filter
        self.endFilterChange()

    @override
    def filterAcceptsRow(self, source_row: int, source_parent: QModelIndex | QPersistentModelIndex) -> bool:
        record = self.sourceModel().index(source_row, 0, source_parent).data(RECORD_ROLE)
        return isinstance(record, ToolRow) and self._filter.matches(record)

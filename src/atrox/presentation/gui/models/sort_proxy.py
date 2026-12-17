from __future__ import annotations

from PySide6.QtCore import QObject, QSortFilterProxyModel, Qt

from atrox.presentation.gui.models.record_table_model import SORT_ROLE


class RecordSortProxy(QSortFilterProxyModel):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.setSortRole(SORT_ROLE)
        self.setSortCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.setDynamicSortFilter(True)

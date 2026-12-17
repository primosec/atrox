from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtWidgets import QTabWidget, QWidget

from atrox.domain.entities import AuditEvent, ExecutionRecord
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.models.history_columns import AUDIT_COLUMNS, execution_columns
from atrox.presentation.gui.pages.base import Page
from atrox.presentation.gui.pages.tools.catalog_loader import fetch_all_tools
from atrox.presentation.gui.presenters.tool_rows import tool_names
from atrox.presentation.gui.widgets.record_table import RecordTable
from atrox.presentation.gui.widgets.style import make_button

HISTORY_LIMIT = 500


@dataclass(frozen=True, slots=True)
class HistorySnapshot:
    executions: tuple[ExecutionRecord, ...]
    audit: tuple[AuditEvent, ...]
    tool_names: dict[int, str]


class HistoryPage(Page):
    def __init__(self, context: GuiContext, parent: QWidget | None = None) -> None:
        super().__init__(
            context,
            "Histórico",
            "Execuções registradas e eventos de auditoria. Segredos são redigidos antes do registro.",
            parent,
        )
        self._names: dict[int, str] = {}
        self._executions: RecordTable[ExecutionRecord] = RecordTable(
            execution_columns(self._names), key=lambda record: record.id, sort_column=3, descending=True
        )
        self._audit: RecordTable[AuditEvent] = RecordTable(AUDIT_COLUMNS, key=lambda event: event.id, descending=True)
        tabs = QTabWidget()
        tabs.addTab(self._executions, "Execuções")
        tabs.addTab(self._audit, "Auditoria")
        self.add_header_action(make_button("Atualizar", self.refresh))
        self.content.addWidget(tabs, 1)

    def refresh(self) -> None:
        container = self.context.container

        def load() -> HistorySnapshot:
            return HistorySnapshot(
                executions=tuple(container.executions.history(HISTORY_LIMIT)),
                audit=tuple(container.audit.recent(HISTORY_LIMIT)),
                tool_names=tool_names(fetch_all_tools(container.catalog)),
            )

        self.context.tasks.run(load, on_success=self.show_snapshot)

    def show_snapshot(self, snapshot: HistorySnapshot) -> None:
        self._names.clear()
        self._names.update(snapshot.tool_names)
        self._executions.set_records(snapshot.executions)
        self._audit.set_records(snapshot.audit)

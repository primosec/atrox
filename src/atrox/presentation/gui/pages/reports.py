from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFileDialog, QSplitter, QWidget

from atrox.domain.entities import ReportReference
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.dialogs.report_editor import ReportDraft, ReportEditorDialog, ReportFormOptions
from atrox.presentation.gui.feedback import show_info
from atrox.presentation.gui.models.misc_columns import report_columns
from atrox.presentation.gui.pages.base import Page
from atrox.presentation.gui.pages.tools.catalog_loader import fetch_all_tools
from atrox.presentation.gui.presenters.tool_rows import tool_names
from atrox.presentation.gui.widgets.markdown_view import SafeMarkdownView
from atrox.presentation.gui.widgets.record_table import RecordTable
from atrox.presentation.gui.widgets.style import ButtonVariant, make_button

REPORTS_LIMIT = 200
EXECUTIONS_FOR_REPORTS = 100
PLACEHOLDER = "Selecione um relatório para visualizar o conteúdo."


class ReportsPage(Page):
    def __init__(self, context: GuiContext, parent: QWidget | None = None) -> None:
        super().__init__(
            context,
            "Relatórios",
            "Relatórios Markdown armazenados localmente. O banco guarda apenas o índice e o hash de cada arquivo.",
            parent,
        )
        self._names: dict[int, str] = {}
        self._table: RecordTable[ReportReference] = RecordTable(
            report_columns(self._names), key=lambda report: report.id, sort_column=1, descending=True
        )
        self._viewer = SafeMarkdownView()
        self._viewer.setPlaceholderText(PLACEHOLDER)
        self._export = make_button("Exportar", self._export_selected)
        self._table.selection_changed.connect(self._on_selection)
        self.add_header_action(make_button("Novo relatório", self._create, variant=ButtonVariant.PRIMARY))
        self.add_header_action(self._export)
        self.add_header_action(make_button("Atualizar", self.refresh))
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._table)
        splitter.addWidget(self._viewer)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        self.content.addWidget(splitter, 1)
        self._on_selection()

    def refresh(self) -> None:
        container = self.context.container

        def load() -> tuple[tuple[ReportReference, ...], dict[int, str]]:
            return tuple(container.reports.recent(REPORTS_LIMIT)), tool_names(fetch_all_tools(container.catalog))

        self.context.tasks.run(load, on_success=self._show)

    def _show(self, loaded: tuple[tuple[ReportReference, ...], dict[int, str]]) -> None:
        reports, names = loaded
        self._names.clear()
        self._names.update(names)
        self._table.set_records(reports)

    def _on_selection(self) -> None:
        report = self._table.selected_record()
        self._export.setEnabled(report is not None)
        if report is None or report.id is None:
            self._viewer.clear()
            return
        report_id = report.id
        self.context.tasks.run(
            lambda: self.context.container.reports.read(report_id),
            on_success=self._viewer.show_markdown,
        )

    def _create(self) -> None:
        container = self.context.container

        def load() -> ReportFormOptions:
            tools = fetch_all_tools(container.catalog)
            return ReportFormOptions(
                tools=tools,
                executions=tuple(container.executions.history(EXECUTIONS_FOR_REPORTS)),
                tool_names=tool_names(tools),
            )

        self.context.tasks.run(load, on_success=self._open_editor)

    def _open_editor(self, options: ReportFormOptions) -> None:
        dialog = ReportEditorDialog(options, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        draft = dialog.draft()
        self.context.tasks.run(lambda: self._save(draft), on_success=lambda _: self.refresh())

    def _save(self, draft: ReportDraft) -> ReportReference:
        return self.context.container.reports.create(
            draft.title,
            draft.body,
            tool_id=draft.tool_id,
            execution_id=draft.execution_id,
            scope=draft.scope,
            environment=draft.environment,
        )

    def _export_selected(self) -> None:
        report = self._table.selected_record()
        if report is None or report.id is None:
            return
        destination, _ = QFileDialog.getSaveFileName(self, "Exportar relatório", report.path.name, "Markdown (*.md)")
        if not destination:
            return
        report_id, target = report.id, Path(destination)
        self.context.tasks.run(
            lambda: self.context.container.reports.export(report_id, target),
            on_success=lambda path: show_info(self, "Relatório exportado", f"Relatório exportado para {path}"),
        )

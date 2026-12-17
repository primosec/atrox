from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSplitter, QStackedWidget, QVBoxLayout, QWidget

from atrox.application.dto import ToolDetails
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.models import ToolFilterProxy
from atrox.presentation.gui.models.tool_columns import TOOL_COLUMNS
from atrox.presentation.gui.pages.tools.catalog_loader import load_catalog
from atrox.presentation.gui.pages.tools.details_panel import ToolDetailsPanel
from atrox.presentation.gui.pages.tools.filter_bar import ToolFilterBar
from atrox.presentation.gui.pages.tools.tool_actions import ToolActions, awaits_approval
from atrox.presentation.gui.pages.tools.tool_page import ToolPageView
from atrox.presentation.gui.presenters.tool_rows import CatalogSnapshot, ToolRow
from atrox.presentation.gui.widgets.record_table import RecordTable
from atrox.presentation.gui.widgets.style import ButtonVariant, make_button, scrollable

DETAILS_MIN_WIDTH = 320


class ToolCatalogView(QWidget):
    def __init__(
        self,
        context: GuiContext,
        *,
        category_slugs: frozenset[str] = frozenset(),
        allow_execution: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._context = context
        self._category_slugs = category_slugs
        self._snapshot: CatalogSnapshot | None = None
        self._fixed_category_ids: frozenset[int] = frozenset()
        self._filter_bar = ToolFilterBar(show_category=not category_slugs)
        self._proxy = ToolFilterProxy()
        self._table: RecordTable[ToolRow] = RecordTable(
            TOOL_COLUMNS, key=lambda row: row.tool_id, proxy=self._proxy, sort_column=1
        )
        self._details = ToolDetailsPanel()
        self._actions = ToolActions(context, self)
        self._page = ToolPageView(context, self._actions, allow_execution=allow_execution)
        self._stack = QStackedWidget()
        self._count = QLabel()
        self._count.setProperty("role", "secondary")
        self._run = make_button("Executar", self._run_selected, variant=ButtonVariant.PRIMARY)
        self._run.setVisible(allow_execution)
        self._open = make_button("Abrir página", self._open_selected)
        self._edit = make_button("Editar metadados", self._edit_selected)
        self._favorite = make_button("Favoritar", self._toggle_favorite)
        self._profile = make_button("Perfil de execução", self._assign_profile)
        self._approve = make_button("Revisar e aprovar", self._approve_suggested)
        self._remove = make_button("Remover", self._remove_selected, variant=ButtonVariant.DANGER)
        self._filter_bar.changed.connect(self._apply_filter)
        self._table.selection_changed.connect(self._on_selection_changed)
        self._table.record_activated.connect(lambda _: self._open_selected())
        self._actions.changed.connect(self.refresh)
        self._page.back_requested.connect(self.show_catalog)
        self._build_layout()
        self._on_selection_changed()

    @property
    def table(self) -> RecordTable[ToolRow]:
        return self._table

    @property
    def run_button(self) -> QPushButton:
        return self._run

    @property
    def open_button(self) -> QPushButton:
        return self._open

    @property
    def page(self) -> ToolPageView:
        return self._page

    @property
    def showing_page(self) -> bool:
        return self._stack.currentWidget() is self._page

    def refresh(self) -> None:
        catalog = self._context.container.catalog
        self._context.tasks.run(lambda: load_catalog(catalog), on_success=self.show_snapshot)
        if self.showing_page:
            self._page.reload()

    def open_tool(self, tool_id: int) -> None:
        self._page.load(tool_id)
        self._stack.setCurrentWidget(self._page)

    def show_catalog(self) -> None:
        self._stack.setCurrentIndex(0)

    def show_snapshot(self, snapshot: CatalogSnapshot) -> None:
        self._snapshot = snapshot
        self._page.set_reference_data(snapshot.categories, snapshot.profiles)
        self._fixed_category_ids = snapshot.category_ids(self._category_slugs)
        self._filter_bar.set_options(snapshot.categories, snapshot.tags)
        self._table.set_records(snapshot.rows())
        self._apply_filter()

    def set_search_text(self, text: str) -> None:
        self.show_catalog()
        self._filter_bar.set_text(text)

    def register_manual(self) -> None:
        categories = self._snapshot.categories if self._snapshot else ()
        self._actions.register_manual(categories)

    def _build_layout(self) -> None:
        table_area = QWidget()
        table_layout = QVBoxLayout(table_area)
        table_layout.setContentsMargins(0, 0, 0, 0)
        table_layout.addWidget(self._table, 1)
        table_layout.addWidget(self._count)
        details_area = scrollable(self._details)
        details_area.setMinimumWidth(DETAILS_MIN_WIDTH)
        details_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(table_area)
        splitter.addWidget(details_area)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        actions = QHBoxLayout()
        for button in (self._run, self._open, self._edit, self._favorite, self._profile, self._approve):
            actions.addWidget(button)
        actions.addStretch(1)
        actions.addWidget(self._remove)
        browser = QWidget()
        browser_layout = QVBoxLayout(browser)
        browser_layout.setContentsMargins(0, 0, 0, 0)
        browser_layout.setSpacing(10)
        browser_layout.addWidget(self._filter_bar)
        browser_layout.addWidget(splitter, 1)
        browser_layout.addLayout(actions)
        self._stack.addWidget(browser)
        self._stack.addWidget(self._page)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._stack)

    def _apply_filter(self) -> None:
        tool_filter = self._filter_bar.build_filter()
        if self._category_slugs:
            tool_filter = replace(tool_filter, category_ids=self._fixed_category_ids or frozenset({-1}))
        self._proxy.set_filter(tool_filter)
        total = len(self._snapshot.tools) if self._snapshot else 0
        self._count.setText(f"{self._table.visible_count()} de {total} ferramentas exibidas")

    def _on_selection_changed(self) -> None:
        row = self._table.selected_record()
        for button in (self._run, self._open, self._edit, self._favorite, self._profile, self._remove):
            button.setEnabled(row is not None)
        profiles = self._snapshot.profiles if self._snapshot else ()
        self._approve.setVisible(row is not None and awaits_approval(row.tool, profiles))
        if row is None:
            self._details.show_empty()
            return
        self._favorite.setText("Remover dos favoritos" if row.tool.favorite else "Favoritar")
        tool_id = row.tool_id
        self._context.tasks.run(
            lambda: self._context.container.catalog.details(tool_id),
            on_success=self._show_details,
        )

    def _show_details(self, details: ToolDetails) -> None:
        row = self._table.selected_record()
        if row is not None and row.tool_id == details.tool.id:
            self._details.show_details(details)

    def _open_selected(self) -> None:
        row = self._table.selected_record()
        if row is not None:
            self.open_tool(row.tool_id)

    def _run_selected(self) -> None:
        row = self._table.selected_record()
        if row is not None:
            self._actions.run(row.tool)

    def _edit_selected(self) -> None:
        row = self._table.selected_record()
        if row is not None and self._snapshot is not None:
            self._actions.edit(row.tool, self._snapshot.categories)

    def _toggle_favorite(self) -> None:
        row = self._table.selected_record()
        if row is not None:
            self._actions.toggle_favorite(row.tool)

    def _assign_profile(self) -> None:
        row = self._table.selected_record()
        if row is not None and self._snapshot is not None:
            self._actions.assign_profile(row.tool, self._snapshot.profiles)

    def _approve_suggested(self) -> None:
        row = self._table.selected_record()
        if row is not None and self._snapshot is not None:
            self._actions.approve_suggested(row.tool, self._snapshot.profiles)

    def _remove_selected(self) -> None:
        row = self._table.selected_record()
        if row is not None:
            self._actions.remove(row.tool)

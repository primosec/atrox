from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from atrox.application.dto import DashboardSnapshot
from atrox.domain.entities import Tool
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.navigation import PageKey
from atrox.presentation.gui.pages.base import Page
from atrox.presentation.gui.pages.dashboard.sections import (
    audit_entries,
    backup_summary,
    database_rows,
    execution_entries,
    report_entries,
    warning_entries,
)
from atrox.presentation.gui.presenters.formatting import format_datetime
from atrox.presentation.gui.theme import Level
from atrox.presentation.gui.widgets.bar_list import BarList
from atrox.presentation.gui.widgets.card import Card
from atrox.presentation.gui.widgets.empty_state import EmptyState
from atrox.presentation.gui.widgets.key_value_view import KeyValueView
from atrox.presentation.gui.widgets.list_card import ListCard
from atrox.presentation.gui.widgets.stat_card import StatCard
from atrox.presentation.gui.widgets.style import make_button, scrollable

EMPTY_CATALOG_MESSAGE = (
    "Adicione um diretório de ferramentas em Ferramentas, aba Diretórios e indexação, e execute a reindexação. "
    "O scanner apenas lê metadados e nunca executa arquivos."
)


class DashboardPage(Page):
    def __init__(self, context: GuiContext, parent: QWidget | None = None) -> None:
        super().__init__(context, "Dashboard", "Visão geral com dados reais do catálogo, execuções e ambiente.", parent)
        self._snapshot: DashboardSnapshot | None = None
        self._tools_card = StatCard("Ferramentas catalogadas")
        self._labs_card = StatCard("Laboratórios cadastrados")
        self._running_card = StatCard("Execuções em andamento")
        self._backup_card = StatCard("Último backup")
        self._empty = EmptyState(
            "Nenhuma ferramenta catalogada",
            EMPTY_CATALOG_MESSAGE,
            action_text="Configurar diretórios",
            on_action=context.events.directories_requested.emit,
        )
        self._categories = BarList()
        self._categories_empty = QLabel("Sem ferramentas para agrupar.")
        self._categories_empty.setProperty("role", "secondary")
        self._warnings = ListCard("Avisos", "Nenhum aviso no momento.")
        self._executions = ListCard("Execuções recentes", "Nenhuma execução registrada.")
        self._audit = ListCard("Auditoria recente", "Nenhum evento registrado.")
        self._reports = ListCard("Relatórios recentes", "Nenhum relatório criado.")
        self._database = KeyValueView()
        self._favorites = QVBoxLayout()
        self._generated = QLabel()
        self._generated.setProperty("role", "secondary")
        self.add_header_action(self._generated)
        self.add_header_action(make_button("Atualizar", self.refresh))
        self.content.addWidget(scrollable(self._build_body()))

    @property
    def snapshot(self) -> DashboardSnapshot | None:
        return self._snapshot

    def refresh(self) -> None:
        self.context.tasks.run(self.context.container.dashboard.snapshot, on_success=self.show_snapshot)

    def show_snapshot(self, snapshot: DashboardSnapshot) -> None:
        self._snapshot = snapshot
        self._tools_card.set_value(str(snapshot.total_tools), Level.ACCENT)
        self._labs_card.set_value(str(snapshot.labs_count))
        running_level = Level.ACCENT if snapshot.running_executions else Level.NEUTRAL
        self._running_card.set_value(str(snapshot.running_executions), running_level)
        backup_text, backup_level = backup_summary(snapshot.database)
        self._backup_card.set_value(backup_text, backup_level)
        self._empty.setVisible(snapshot.total_tools == 0)
        category_items = [(item.category, item.count) for item in snapshot.tools_by_category]
        self._categories.set_items(category_items)
        self._categories.setVisible(bool(category_items))
        self._categories_empty.setVisible(not category_items)
        self._warnings.set_entries(warning_entries(snapshot))
        self._executions.set_entries(execution_entries(snapshot.recent_executions))
        self._audit.set_entries(audit_entries(snapshot.recent_audit))
        self._reports.set_entries(report_entries(snapshot.recent_reports))
        self._database.set_rows(database_rows(snapshot.database))
        self._show_favorites(snapshot.favorites)
        self._generated.setText(f"Atualizado em {format_datetime(snapshot.generated_at)}")

    def _build_body(self) -> QWidget:
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(14)
        stats = QHBoxLayout()
        stats.setSpacing(12)
        for card in (self._tools_card, self._labs_card, self._running_card, self._backup_card):
            stats.addWidget(card, 1)
        layout.addLayout(stats)
        layout.addWidget(self._empty)
        layout.addLayout(self._grid())
        layout.addStretch(1)
        return body

    def _grid(self) -> QGridLayout:
        categories = Card("Ferramentas por categoria")
        categories.add_widget(self._categories)
        categories.add_widget(self._categories_empty)
        categories.body.addStretch(1)
        favorites = Card("Favoritos")
        favorites.body.addLayout(self._favorites)
        favorites.body.addStretch(1)
        database = Card("Banco de dados")
        database.add_widget(self._database)
        database.body.addStretch(1)
        grid = QGridLayout()
        grid.setSpacing(12)
        grid.addWidget(categories, 0, 0)
        grid.addWidget(self._warnings, 0, 1)
        grid.addWidget(self._executions, 1, 0)
        grid.addWidget(self._audit, 1, 1)
        grid.addWidget(favorites, 2, 0)
        grid.addWidget(database, 2, 1)
        grid.addWidget(self._reports, 3, 0, 1, 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        return grid

    def _show_favorites(self, favorites: tuple[Tool, ...]) -> None:
        while self._favorites.count():
            item = self._favorites.takeAt(0)
            widget = item.widget() if item is not None else None
            if widget is not None:
                widget.deleteLater()
        if not favorites:
            hint = QLabel("Marque ferramentas como favoritas no catálogo para criar atalhos aqui.")
            hint.setProperty("role", "secondary")
            hint.setWordWrap(True)
            self._favorites.addWidget(hint)
            return
        for tool in favorites:
            self._favorites.addWidget(make_button(tool.name, self._tool_opener(tool.name)))

    def _tool_opener(self, name: str) -> Callable[[], None]:
        def open_tool() -> None:
            self.context.events.tool_search_requested.emit(name)
            self.context.events.navigation_requested.emit(PageKey.TOOLS)

        return open_tool

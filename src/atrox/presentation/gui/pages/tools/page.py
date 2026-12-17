from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSplitter, QTabWidget, QWidget

from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.pages.base import Page
from atrox.presentation.gui.pages.tools.catalog_view import ToolCatalogView
from atrox.presentation.gui.pages.tools.directories_panel import DirectoriesPanel
from atrox.presentation.gui.pages.tools.scan_panel import ScanPanel
from atrox.presentation.gui.widgets.style import make_button

CATALOG_TAB = 0
DIRECTORIES_TAB = 1


class ToolsPage(Page):
    def __init__(self, context: GuiContext, parent: QWidget | None = None) -> None:
        super().__init__(
            context,
            "Ferramentas",
            "Catálogo local com busca, filtros, revisão de metadados e execução controlada.",
            parent,
        )
        self._catalog = ToolCatalogView(context)
        self._directories = DirectoriesPanel(context)
        self._scan = ScanPanel(context)
        self._scan.finished.connect(lambda _: self._catalog.refresh())
        self._tabs = QTabWidget()
        self._tabs.addTab(self._catalog, "Catálogo")
        self._tabs.addTab(self._indexing_area(), "Diretórios e indexação")
        self.add_header_action(make_button("Cadastrar manualmente", self._catalog.register_manual))
        self.add_header_action(make_button("Atualizar", self.refresh))
        self.content.addWidget(self._tabs, 1)
        context.events.tool_search_requested.connect(self.search)
        context.events.directories_requested.connect(self.show_directories)

    @property
    def catalog(self) -> ToolCatalogView:
        return self._catalog

    @property
    def scan_panel(self) -> ScanPanel:
        return self._scan

    def refresh(self) -> None:
        self._catalog.refresh()
        self._directories.refresh()

    def search(self, text: str) -> None:
        self._tabs.setCurrentIndex(CATALOG_TAB)
        self._catalog.set_search_text(text)

    def show_directories(self) -> None:
        self._tabs.setCurrentIndex(DIRECTORIES_TAB)

    def _indexing_area(self) -> QSplitter:
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._directories)
        splitter.addWidget(self._scan)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        return splitter

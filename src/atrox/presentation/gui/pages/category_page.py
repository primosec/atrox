from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from PySide6.QtWidgets import QTabWidget, QVBoxLayout, QWidget

from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.pages.base import Page
from atrox.presentation.gui.pages.tools.catalog_view import ToolCatalogView
from atrox.presentation.gui.widgets.development_notice import DevelopmentNotice
from atrox.presentation.gui.widgets.style import make_button, scrollable


@dataclass(frozen=True, slots=True)
class PendingFeature:
    title: str
    description: str


@dataclass(frozen=True, slots=True)
class CategoryPageSpec:
    title: str
    subtitle: str
    category_slugs: frozenset[str]
    pending: tuple[PendingFeature, ...] = ()
    allow_execution: bool = True


def pending_features_panel(features: Sequence[PendingFeature]) -> QWidget:
    panel = QWidget()
    layout = QVBoxLayout(panel)
    layout.setContentsMargins(8, 10, 8, 8)
    layout.setSpacing(12)
    for feature in features:
        layout.addWidget(DevelopmentNotice(feature.title, feature.description))
    layout.addStretch(1)
    return scrollable(panel)


class CategoryPage(Page):
    def __init__(self, context: GuiContext, spec: CategoryPageSpec, parent: QWidget | None = None) -> None:
        super().__init__(context, spec.title, spec.subtitle, parent)
        self._catalog = ToolCatalogView(
            context,
            category_slugs=spec.category_slugs,
            allow_execution=spec.allow_execution,
        )
        self._tabs = QTabWidget()
        self._tabs.addTab(self._catalog, "Ferramentas")
        if spec.pending:
            self._tabs.addTab(pending_features_panel(spec.pending), "Em desenvolvimento")
        self.add_header_action(make_button("Atualizar", self.refresh))
        self.content.addWidget(self._tabs, 1)

    @property
    def catalog(self) -> ToolCatalogView:
        return self._catalog

    def add_tab(self, widget: QWidget, title: str) -> None:
        self._tabs.insertTab(1, widget, title)

    def refresh(self) -> None:
        self._catalog.refresh()

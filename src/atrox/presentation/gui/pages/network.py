from __future__ import annotations

from PySide6.QtWidgets import QVBoxLayout, QWidget

from atrox.domain.entities import VirtualNetwork
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.models.lab_columns import NETWORK_COLUMNS
from atrox.presentation.gui.pages.category_page import CategoryPage
from atrox.presentation.gui.pages.category_specs import NETWORK_SPEC
from atrox.presentation.gui.pages.labs.inventory_view import InventoryView
from atrox.presentation.gui.pages.labs.overview import LabsOverview, load_overview, unavailable_reason
from atrox.presentation.gui.theme import Level
from atrox.presentation.gui.widgets.banner import Banner

EXPOSURE_NOTICE = (
    "Redes em modo bridge ou direto expõem as VMs à rede do host. NAT permite saída para redes externas. "
    "Para laboratórios de malware, use rede isolada ou nenhuma rede."
)


class NetworkPage(CategoryPage):
    def __init__(self, context: GuiContext, parent: QWidget | None = None) -> None:
        super().__init__(context, NETWORK_SPEC, parent)
        self._networks: InventoryView[VirtualNetwork] = InventoryView(NETWORK_COLUMNS, "Nenhuma rede encontrada")
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 10, 8, 8)
        layout.addWidget(Banner(EXPOSURE_NOTICE, Level.WARNING))
        layout.addWidget(self._networks, 1)
        self.add_tab(panel, "Redes virtuais")

    def refresh(self) -> None:
        super().refresh()
        container = self.context.container
        self.context.tasks.run(lambda: load_overview(container.labs, container.settings), on_success=self._show)

    def _show(self, overview: LabsOverview) -> None:
        if overview.status.operational and not overview.inventory_error:
            self._networks.show_records(overview.networks)
            return
        self._networks.show_unavailable(unavailable_reason(overview))

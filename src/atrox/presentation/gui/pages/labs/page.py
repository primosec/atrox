from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSplitter, QTabWidget, QWidget

from atrox.domain.entities import VirtualMachine, VirtualNetwork
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.models.lab_columns import MACHINE_COLUMNS, NETWORK_COLUMNS
from atrox.presentation.gui.pages.base import Page
from atrox.presentation.gui.pages.labs.inventory_view import InventoryView
from atrox.presentation.gui.pages.labs.labs_section import LabsSection
from atrox.presentation.gui.pages.labs.overview import LabsOverview, load_overview, unavailable_reason
from atrox.presentation.gui.pages.labs.status_panel import VirtualizationStatusPanel
from atrox.presentation.gui.widgets.style import make_button, scrollable

STATUS_PANEL_WIDTH = 330


class LabsPage(Page):
    def __init__(self, context: GuiContext, parent: QWidget | None = None) -> None:
        super().__init__(
            context,
            "Laboratórios",
            "Integração QEMU/KVM via libvirt: estado, VMs, redes, snapshots e avaliação de isolamento.",
            parent,
        )
        self._status = VirtualizationStatusPanel()
        self._labs = LabsSection(context)
        self._machines: InventoryView[VirtualMachine] = InventoryView(MACHINE_COLUMNS, "Nenhuma VM encontrada")
        self._networks: InventoryView[VirtualNetwork] = InventoryView(NETWORK_COLUMNS, "Nenhuma rede encontrada")
        self._labs.operations.changed.connect(self.refresh)
        tabs = QTabWidget()
        tabs.addTab(self._labs, "Laboratórios")
        tabs.addTab(self._machines, "Máquinas virtuais")
        tabs.addTab(self._networks, "Redes virtuais")
        status_area = scrollable(self._status)
        status_area.setMinimumWidth(STATUS_PANEL_WIDTH)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(status_area)
        splitter.addWidget(tabs)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        splitter.setSizes([STATUS_PANEL_WIDTH, STATUS_PANEL_WIDTH * 3])
        self.add_header_action(make_button("Atualizar", self.refresh))
        self.content.addWidget(splitter, 1)

    def refresh(self) -> None:
        container = self.context.container
        self.context.tasks.run(lambda: load_overview(container.labs, container.settings), on_success=self.show_overview)

    def show_overview(self, overview: LabsOverview) -> None:
        self._status.show_status(overview.status, overview.connection_uri)
        self._labs.show_overview(overview)
        if overview.status.operational and not overview.inventory_error:
            self._machines.show_records(overview.machines)
            self._networks.show_records(overview.networks)
            return
        reason = unavailable_reason(overview)
        self._machines.show_unavailable(reason)
        self._networks.show_unavailable(reason)

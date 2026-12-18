from __future__ import annotations

from port_inventory.application.service import InventoryService
from port_inventory.infrastructure.clock import SystemClock
from port_inventory.infrastructure.resolver import SystemResolver
from port_inventory.infrastructure.service_loader import load_services
from port_inventory.infrastructure.tcp_prober import TcpConnectProber
from port_inventory.infrastructure.threaded_sweeper import ThreadedSweeper


def create_inventory_service() -> InventoryService:
    return InventoryService(ThreadedSweeper(TcpConnectProber()), SystemResolver(), load_services(), SystemClock())

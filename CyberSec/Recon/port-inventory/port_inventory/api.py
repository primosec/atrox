from __future__ import annotations

from port_inventory import TOOL_ID, TOOL_NAME, TOOL_VERSION
from port_inventory.application.options import InventoryOptions
from port_inventory.application.service import InventoryService
from port_inventory.composition import create_inventory_service
from port_inventory.domain.errors import (
    InvalidOptionError,
    InvalidTargetError,
    InventoryError,
    OutOfScopeError,
    ResolutionError,
)
from port_inventory.domain.ports import parse_ports
from port_inventory.domain.result import HostInventory, InventoryResult, OpenPort, ScanPlan
from port_inventory.domain.scope import Scope
from port_inventory.domain.services import PortSet
from port_inventory.domain.target import InventoryTarget, parse_target
from port_inventory.reports.atrox_result import result_fields
from port_inventory.reports.json_report import render_json, result_document
from port_inventory.reports.text_report import render_plan, render_text

__all__ = [
    "TOOL_ID",
    "TOOL_NAME",
    "TOOL_VERSION",
    "HostInventory",
    "InvalidOptionError",
    "InvalidTargetError",
    "InventoryError",
    "InventoryOptions",
    "InventoryResult",
    "InventoryService",
    "InventoryTarget",
    "OpenPort",
    "OutOfScopeError",
    "PortSet",
    "ResolutionError",
    "ScanPlan",
    "Scope",
    "create_inventory_service",
    "parse_ports",
    "parse_target",
    "render_json",
    "render_plan",
    "render_text",
    "result_document",
    "result_fields",
]

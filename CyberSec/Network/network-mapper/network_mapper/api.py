from __future__ import annotations

from network_mapper import TOOL_ID, TOOL_NAME, TOOL_VERSION
from network_mapper.application.options import MapOptions
from network_mapper.application.service import NetworkMapService
from network_mapper.composition import create_map_service
from network_mapper.domain.errors import (
    InvalidOptionError,
    InvalidTargetError,
    LocalNetworkError,
    MapperError,
    OutOfScopeError,
)
from network_mapper.domain.hardware import DeviceKind, Hardware, MacKind
from network_mapper.domain.result import ActiveHost, MapPlan, MapResult
from network_mapper.domain.target import MapTarget, TargetKind, parse_target
from network_mapper.reports.atrox_result import result_fields
from network_mapper.reports.json_report import SCHEMA_VERSION, render_json, result_document
from network_mapper.reports.text_report import render_plan, render_text

__all__ = [
    "SCHEMA_VERSION",
    "TOOL_ID",
    "TOOL_NAME",
    "TOOL_VERSION",
    "ActiveHost",
    "DeviceKind",
    "Hardware",
    "InvalidOptionError",
    "InvalidTargetError",
    "LocalNetworkError",
    "MacKind",
    "MapOptions",
    "MapPlan",
    "MapResult",
    "MapTarget",
    "MapperError",
    "NetworkMapService",
    "OutOfScopeError",
    "TargetKind",
    "create_map_service",
    "parse_target",
    "render_json",
    "render_plan",
    "render_text",
    "result_document",
    "result_fields",
]

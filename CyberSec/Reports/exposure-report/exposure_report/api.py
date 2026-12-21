from __future__ import annotations

from exposure_report import TOOL_ID, TOOL_NAME, TOOL_VERSION
from exposure_report.application.documents import RejectedDocumentError, load_document
from exposure_report.application.options import ReportOptions
from exposure_report.application.service import ExposureReportService
from exposure_report.composition import create_report_service
from exposure_report.domain.assets import Asset, AssetKind
from exposure_report.domain.errors import (
    DocumentError,
    ExposureReportError,
    InputDirectoryError,
    InvalidInputError,
    OutputDirectoryError,
)
from exposure_report.domain.findings import Finding, FindingCategory
from exposure_report.domain.inventory import Inventory, InventoryEntry
from exposure_report.domain.report import ExposureReport, ReportPlan, WrittenReport
from exposure_report.domain.severity import Severity, SeverityBasis
from exposure_report.domain.sources import SkippedFile, SkipReason, SourceFile
from exposure_report.readers.registry import default_readers
from exposure_report.rendering.atrox_result import result_fields
from exposure_report.rendering.json_report import render_json, result_document
from exposure_report.rendering.markdown_escape import markdown_text
from exposure_report.rendering.markdown_report import render_markdown
from exposure_report.rendering.text_report import render_plan, render_text

__all__ = [
    "TOOL_ID",
    "TOOL_NAME",
    "TOOL_VERSION",
    "Asset",
    "AssetKind",
    "DocumentError",
    "ExposureReport",
    "ExposureReportError",
    "ExposureReportService",
    "Finding",
    "FindingCategory",
    "InputDirectoryError",
    "InvalidInputError",
    "Inventory",
    "InventoryEntry",
    "OutputDirectoryError",
    "RejectedDocumentError",
    "ReportOptions",
    "ReportPlan",
    "Severity",
    "SeverityBasis",
    "SkipReason",
    "SkippedFile",
    "SourceFile",
    "WrittenReport",
    "create_report_service",
    "default_readers",
    "load_document",
    "markdown_text",
    "render_json",
    "render_markdown",
    "render_plan",
    "render_text",
    "result_document",
    "result_fields",
]

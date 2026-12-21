from __future__ import annotations

from metadata_extractor import TOOL_ID, TOOL_NAME, TOOL_VERSION
from metadata_extractor.application.options import ExtractionOptions
from metadata_extractor.application.service import ExtractionService
from metadata_extractor.composition import create_extraction_service
from metadata_extractor.domain.errors import ExtractionError, InvalidOptionError, InvalidTargetError
from metadata_extractor.domain.fields import FieldCategory, FieldKind, GpsPosition, MetadataField
from metadata_extractor.domain.file_types import FileType, detect_type
from metadata_extractor.domain.privacy import Finding, FindingKind, Severity
from metadata_extractor.domain.report import (
    ExtractionPlan,
    ExtractionResult,
    FileReport,
    FileStatus,
    PlannedFile,
    TargetKind,
)
from metadata_extractor.reports.atrox_result import result_fields
from metadata_extractor.reports.json_report import SCHEMA_VERSION, render_json, result_document
from metadata_extractor.reports.text_report import render_plan, render_text

__all__ = [
    "SCHEMA_VERSION",
    "TOOL_ID",
    "TOOL_NAME",
    "TOOL_VERSION",
    "ExtractionError",
    "ExtractionOptions",
    "ExtractionPlan",
    "ExtractionResult",
    "ExtractionService",
    "FieldCategory",
    "FieldKind",
    "FileReport",
    "FileStatus",
    "FileType",
    "Finding",
    "FindingKind",
    "GpsPosition",
    "InvalidOptionError",
    "InvalidTargetError",
    "MetadataField",
    "PlannedFile",
    "Severity",
    "TargetKind",
    "create_extraction_service",
    "detect_type",
    "render_json",
    "render_plan",
    "render_text",
    "result_document",
    "result_fields",
]

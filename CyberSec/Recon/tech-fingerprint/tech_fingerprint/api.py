from __future__ import annotations

from tech_fingerprint import TOOL_ID, TOOL_NAME, TOOL_VERSION
from tech_fingerprint.application.options import FingerprintOptions
from tech_fingerprint.application.service import FingerprintService
from tech_fingerprint.composition import create_fingerprint_service
from tech_fingerprint.domain.detection import Detection, Evidence
from tech_fingerprint.domain.errors import (
    FingerprintError,
    InvalidOptionError,
    InvalidTargetError,
    NetworkError,
    SignatureError,
)
from tech_fingerprint.domain.result import FingerprintResult, PlannedRequest
from tech_fingerprint.domain.signatures import Category, EvidenceSource, Technology
from tech_fingerprint.domain.target import WebTarget, parse_target
from tech_fingerprint.reports.atrox_result import result_fields
from tech_fingerprint.reports.json_report import render_json, result_document
from tech_fingerprint.reports.text_report import render_text

__all__ = [
    "TOOL_ID",
    "TOOL_NAME",
    "TOOL_VERSION",
    "Category",
    "Detection",
    "Evidence",
    "EvidenceSource",
    "FingerprintError",
    "FingerprintOptions",
    "FingerprintResult",
    "FingerprintService",
    "InvalidOptionError",
    "InvalidTargetError",
    "NetworkError",
    "PlannedRequest",
    "SignatureError",
    "Technology",
    "WebTarget",
    "create_fingerprint_service",
    "parse_target",
    "render_json",
    "render_text",
    "result_document",
    "result_fields",
]

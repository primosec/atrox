from __future__ import annotations

from url_collector import TOOL_ID, TOOL_NAME, TOOL_VERSION
from url_collector.application.options import CollectionOptions
from url_collector.application.service import CollectorService
from url_collector.composition import create_collector_service
from url_collector.domain.categories import Category, classify
from url_collector.domain.errors import (
    CollectorError,
    ExportError,
    InputFileError,
    InvalidInputError,
    NetworkError,
    ProtocolError,
    SourceError,
)
from url_collector.domain.extraction import extract_candidates
from url_collector.domain.hosts import DomainScope, parse_domain
from url_collector.domain.interest import Interest, interests_of
from url_collector.domain.organization import Organization, OrganizedUrl, organize
from url_collector.domain.result import CollectionPlan, CollectionResult, SourceKind, SourceReport, SourceStatus
from url_collector.domain.sensitivity import is_sensitive_name
from url_collector.domain.urls import CollectedUrl, Rejection, normalize_url
from url_collector.reports.atrox_result import result_fields
from url_collector.reports.json_report import render_json, result_document
from url_collector.reports.text_report import render_plan, render_text

__all__ = [
    "TOOL_ID",
    "TOOL_NAME",
    "TOOL_VERSION",
    "Category",
    "CollectedUrl",
    "CollectionOptions",
    "CollectionPlan",
    "CollectionResult",
    "CollectorError",
    "CollectorService",
    "DomainScope",
    "ExportError",
    "InputFileError",
    "Interest",
    "InvalidInputError",
    "NetworkError",
    "Organization",
    "OrganizedUrl",
    "ProtocolError",
    "Rejection",
    "SourceError",
    "SourceKind",
    "SourceReport",
    "SourceStatus",
    "classify",
    "create_collector_service",
    "extract_candidates",
    "interests_of",
    "is_sensitive_name",
    "normalize_url",
    "organize",
    "parse_domain",
    "render_json",
    "render_plan",
    "render_text",
    "result_document",
    "result_fields",
]

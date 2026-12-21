from __future__ import annotations

import json
from typing import Any

from exposure_report import TOOL_ID, TOOL_NAME, TOOL_VERSION
from exposure_report.domain.findings import Finding
from exposure_report.domain.inventory import InventoryEntry
from exposure_report.domain.report import ExposureReport, ReportPlan
from exposure_report.domain.sources import SkippedFile, SourceFile
from exposure_report.domain.text import printable
from exposure_report.rendering.presentation import observations, status

SCHEMA_VERSION = 1
MAX_JSON_SOURCES = 200
MAX_JSON_SKIPPED = 100
MAX_JSON_ASSETS = 400
MAX_JSON_FINDINGS = 250
MAX_JSON_TEXT = 300


def plan_document(plan: ReportPlan) -> dict[str, Any]:
    limits = plan.limits
    return {
        "input_dir": plan.input_display,
        "output_dir": plan.output_display or None,
        "traffic": "none",
        "title": printable(plan.title, 200),
        "min_severity": plan.min_severity.value,
        "max_age_days": plan.max_age_days,
        "limits": {
            "max_files": limits.max_files,
            "max_depth": limits.max_depth,
            "max_file_bytes": limits.max_file_bytes,
            "max_total_bytes": limits.max_total_bytes,
            "max_entries": limits.max_entries,
            "max_json_depth": limits.max_json_depth,
            "max_assets": limits.max_assets,
            "max_findings": limits.max_findings,
            "max_report_bytes": limits.max_report_bytes,
            "budget_seconds": limits.budget_seconds,
        },
        "files": [{"path": item.display, "size": item.size} for item in plan.files[:MAX_JSON_SOURCES]],
        "files_total": len(plan.files),
        "other_files": plan.other_files,
        "skipped": [_skipped(item) for item in plan.skipped[:MAX_JSON_SKIPPED]],
        "skipped_total": len(plan.skipped),
    }


def result_document(report: ExposureReport) -> dict[str, Any]:
    visible = report.visible_findings
    entries = report.inventory.entries
    written = report.written
    return {
        **_header(),
        "status": status(report),
        "started_at": report.started_at.isoformat(),
        "finished_at": report.finished_at.isoformat(),
        "duration_seconds": round(report.duration_seconds, 3),
        "plan": plan_document(report.plan),
        "sources": [_source(source) for source in report.sources[:MAX_JSON_SOURCES]],
        "skipped": [_skipped(item) for item in report.skipped[:MAX_JSON_SKIPPED]],
        "skipped_total": len(report.skipped),
        "counts": {
            "sources": len(report.sources),
            "assets": len(entries),
            "assets_by_kind": {kind.value: total for kind, total in report.inventory.counts().items()},
            "findings": len(report.findings),
            "findings_by_severity": {severity.value: total for severity, total in report.severity_counts().items()},
            "findings_listed": min(len(visible), MAX_JSON_FINDINGS),
            "findings_below_min_severity": report.hidden_by_severity,
            "stale_sources": len(report.stale_sources()),
        },
        "assets": [_asset(entry) for entry in entries[:MAX_JSON_ASSETS]],
        "unlisted_assets": max(0, len(entries) - MAX_JSON_ASSETS),
        "findings": [_finding(finding) for finding in visible[:MAX_JSON_FINDINGS]],
        "unlisted_findings": max(0, len(visible) - MAX_JSON_FINDINGS),
        "report": None
        if written is None
        else {
            "path": printable(written.path) or None,
            "bytes": written.size,
            "error": printable(written.error) or None,
        },
        "observations": [printable(note) for note in observations(report)],
    }


def render_json(report: ExposureReport) -> str:
    return _dump(result_document(report))


def render_plan_json(plan: ReportPlan) -> str:
    return _dump({**_header(), "plan": plan_document(plan)})


def _header() -> dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "tool": {"id": TOOL_ID, "name": TOOL_NAME, "version": TOOL_VERSION}}


def _source(source: SourceFile) -> dict[str, Any]:
    return {
        "id": source.label,
        "path": source.display,
        "tool_id": source.tool_id,
        "tool_name": source.tool_name,
        "tool_version": printable(source.tool_version, 40),
        "schema_version": source.schema_version,
        "status": printable(source.status, 40),
        "target": printable(source.target, MAX_JSON_TEXT),
        "collected_at": source.collected_at.isoformat() if source.collected_at else None,
        "stale": source.stale,
        "bytes": source.size,
        "sha256": source.sha256,
    }


def _skipped(item: SkippedFile) -> dict[str, Any]:
    return {"path": item.display, "reason": item.reason.value, "detail": printable(item.detail, 160) or None}


def _asset(entry: InventoryEntry) -> dict[str, Any]:
    return {
        "kind": entry.kind.value,
        "value": printable(entry.value, MAX_JSON_TEXT),
        "details": [printable(detail, MAX_JSON_TEXT) for detail in entry.details],
        "sources": [f"F{index}" for index in entry.sources],
    }


def _finding(finding: Finding) -> dict[str, Any]:
    return {
        "severity": finding.severity.value,
        "severity_basis": finding.basis.value,
        "category": finding.category.value,
        "asset": printable(finding.asset, MAX_JSON_TEXT),
        "title": printable(finding.title, MAX_JSON_TEXT),
        "evidence": printable(finding.evidence, 600),
        "recommendation": printable(finding.recommendation, MAX_JSON_TEXT),
        "sources": [f"F{index}" for index in finding.sources],
    }


def _dump(document: dict[str, Any]) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"

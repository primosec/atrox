from __future__ import annotations

import json
from typing import Any

from metadata_extractor import TOOL_ID, TOOL_NAME, TOOL_VERSION
from metadata_extractor.domain.file_types import expected_type
from metadata_extractor.domain.report import ExtractionPlan, ExtractionResult, FileReport
from metadata_extractor.reports.presentation import (
    DETAIL_BUDGET_BYTES,
    observations,
    plan_observations,
    severity_counts,
    status,
    type_counts,
    with_findings,
    with_metadata,
)

SCHEMA_VERSION = 1
TRAFFIC = "none"


def plan_document(plan: ExtractionPlan) -> dict[str, Any]:
    return {
        "traffic": TRAFFIC,
        "limits": _limits(plan),
        "files_total": len(plan.files),
        "bytes_to_read": plan.bytes_to_read,
        "files": [
            {
                "path": item.display,
                "size": item.size,
                "extension": item.extension or None,
                "expected_type": _expected(item.extension),
                "action": item.action.value,
            }
            for item in plan.files
        ],
        "skipped": _skipped(plan),
        "observations": list(plan_observations(plan)),
    }


def result_document(result: ExtractionResult) -> dict[str, Any]:
    counts = severity_counts(result)
    return {
        **_header(result.plan),
        "status": status(result),
        "started_at": result.started_at.isoformat(),
        "finished_at": result.finished_at.isoformat(),
        "duration_seconds": round(result.duration_seconds, 3),
        "traffic": TRAFFIC,
        "limits": _limits(result.plan),
        "summary": {
            "files_planned": len(result.plan.files),
            "files_processed": len(result.files),
            "files_read": result.read_count,
            "files_with_metadata": with_metadata(result),
            "files_with_findings": with_findings(result),
            "findings": {severity.value: count for severity, count in counts.items()},
            "types": {file_type.value: count for file_type, count in type_counts(result.files).items()},
        },
        "files": _files(result.files),
        "skipped": _skipped(result.plan),
        "observations": list(observations(result)),
    }


def render_json(result: ExtractionResult) -> str:
    return _dump(result_document(result))


def render_plan_json(plan: ExtractionPlan) -> str:
    return _dump({**_header(plan), "plan": plan_document(plan)})


def file_document(item: FileReport) -> dict[str, Any]:
    return {
        **_identity(item),
        "gps": [
            {
                "latitude": position.latitude,
                "longitude": position.longitude,
                "altitude": position.altitude,
                "source": position.source,
            }
            for position in item.positions
        ],
        "fields": [
            {
                "category": field.category.value,
                "kind": field.kind.value,
                "label": field.label,
                "value": field.value,
                "source": field.source,
            }
            for field in item.fields
        ],
        "findings": [
            {
                "kind": finding.kind.value,
                "severity": finding.severity.value,
                "title": finding.title,
                "explanation": finding.explanation,
                "evidence": finding.evidence,
            }
            for finding in item.findings
        ],
        "notes": list(item.notes),
        "details_omitted": False,
    }


def _files(files: tuple[FileReport, ...]) -> list[dict[str, Any]]:
    documents: list[dict[str, Any]] = []
    used = 0
    for item in files:
        document = file_document(item)
        size = len(_dump(document).encode())
        if used + size > DETAIL_BUDGET_BYTES:
            document = {
                **_identity(item),
                "field_count": len(item.fields),
                "finding_count": len(item.findings),
                "details_omitted": True,
            }
        else:
            used += size
        documents.append(document)
    return documents


def _identity(item: FileReport) -> dict[str, Any]:
    expected = item.expected_type
    return {
        "path": item.display,
        "size": item.size,
        "sha256": item.sha256,
        "type": item.detected.value,
        "type_label": item.detected.label,
        "extension": item.extension or None,
        "extension_mismatch": expected.value if expected else None,
        "status": item.status.value,
    }


def _header(plan: ExtractionPlan) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": {"id": TOOL_ID, "name": TOOL_NAME, "version": TOOL_VERSION},
        "target": {"path": plan.target_display, "kind": plan.kind.value},
    }


def _limits(plan: ExtractionPlan) -> dict[str, Any]:
    limits = plan.limits
    return {
        "max_files": limits.max_files,
        "max_depth": limits.max_depth,
        "max_size_bytes": limits.max_size_bytes,
        "max_total_bytes": limits.max_total_bytes,
        "max_entries": limits.max_entries,
        "budget_seconds": limits.budget_seconds,
    }


def _skipped(plan: ExtractionPlan) -> dict[str, Any]:
    return {
        "total": plan.skipped_total,
        "by_reason": {reason.value: count for reason, count in plan.skipped_counts.items()},
        "examples": [{"path": entry.display, "reason": entry.reason.value} for entry in plan.skipped],
    }


def _expected(extension: str) -> str | None:
    found = expected_type(extension)
    return found.value if found else None


def _dump(document: dict[str, Any]) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"

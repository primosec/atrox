from __future__ import annotations

import json
from typing import Any

from tech_fingerprint import TOOL_ID, TOOL_VERSION
from tech_fingerprint.domain.detection import Detection, Evidence
from tech_fingerprint.domain.result import FingerprintResult, PlannedRequest

SCHEMA_VERSION = 1


def result_document(result: FingerprintResult) -> dict[str, Any]:
    page = result.page
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": {"id": TOOL_ID, "version": TOOL_VERSION},
        "target": result.target.url,
        "status": "ok" if result.succeeded else "failed",
        "started_at": result.started_at.isoformat(),
        "finished_at": result.finished_at.isoformat(),
        "duration_seconds": round(result.duration_seconds, 3),
        "tls_verification": result.verify_tls,
        "plan": [plan_entry(request) for request in result.plan],
        "response": None
        if page is None
        else {
            "requested_url": page.requested_url,
            "final_url": page.final_url,
            "status": page.status,
            "reason": page.reason,
            "content_type": page.content_type,
            "body_bytes": page.body_bytes,
            "truncated": page.truncated,
            "tls_verified": page.tls_verified,
            "redirects": [
                {"status": redirect.status, "from": redirect.source, "to": redirect.location}
                for redirect in page.redirects
            ],
            "notes": list(page.notes),
        },
        "technologies": [technology_entry(detection) for detection in result.detections],
        "unidentified_declarations": [evidence_entry(evidence) for evidence in result.declarations],
        "errors": list(result.errors),
    }


def plan_entry(request: PlannedRequest) -> dict[str, str]:
    return {
        "method": request.method,
        "destination": request.destination,
        "description": request.description,
        "traffic": request.traffic,
    }


def technology_entry(detection: Detection) -> dict[str, Any]:
    return {
        "name": detection.name,
        "category": detection.category.value,
        "category_label": detection.category.label,
        "version": detection.version or None,
        "version_source": detection.version_source.value if detection.version_source else None,
        "confidence": detection.confidence,
        "evidence": [evidence_entry(evidence) for evidence in detection.evidence],
        "implied_by": list(detection.implied_by),
    }


def evidence_entry(evidence: Evidence) -> dict[str, str]:
    return {"source": evidence.source.value, "key": evidence.key, "value": evidence.value}


def render_json(result: FingerprintResult) -> str:
    return json.dumps(result_document(result), ensure_ascii=False, indent=2) + "\n"


def render_plan_json(result_plan: tuple[PlannedRequest, ...], target_url: str) -> str:
    document = {
        "schema_version": SCHEMA_VERSION,
        "tool": {"id": TOOL_ID, "version": TOOL_VERSION},
        "target": target_url,
        "plan": [plan_entry(r) for r in result_plan],
    }
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"

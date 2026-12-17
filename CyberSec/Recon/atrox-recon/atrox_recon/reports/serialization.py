from __future__ import annotations

from dataclasses import fields, is_dataclass
from datetime import datetime
from enum import Enum

from atrox_recon import TOOL_NAME
from atrox_recon.domain.result import ReconResult
from atrox_recon.reports.summary import technical_summary

SCHEMA_VERSION = 1


def to_plain(value: object) -> object:
    if is_dataclass(value) and not isinstance(value, type):
        return {field.name: to_plain(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, tuple | list):
        return [to_plain(item) for item in value]
    if isinstance(value, dict):
        return {str(key): to_plain(item) for key, item in value.items()}
    return value


def result_document(result: ReconResult) -> dict[str, object]:
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": {"id": result.tool_id, "name": TOOL_NAME, "version": result.tool_version},
        "target": to_plain(result.target),
        "status": result.status.value,
        "started_at": result.started_at.isoformat(),
        "finished_at": result.finished_at.isoformat(),
        "duration_seconds": round(result.duration_seconds, 3),
        "resolver": result.resolver,
        "executed_modules": [module.value for module in result.executed_modules],
        "summary": list(technical_summary(result)),
        "findings": to_plain(result.findings),
        "errors": list(result.errors),
        "sources": to_plain(result.sources),
        "plan": to_plain(result.plan),
        "modules": to_plain(result.modules),
        "data": {
            "domain": to_plain(result.domain),
            "dns": to_plain(result.dns),
            "rdap": to_plain(result.rdap),
            "ip": to_plain(result.ip),
            "subdomains": to_plain(result.subdomains),
            "tls": to_plain(result.tls),
            "http": to_plain(result.http),
        },
    }

from __future__ import annotations

import json
from typing import Any

from url_collector import TOOL_ID, TOOL_VERSION
from url_collector.domain.intake import Discard
from url_collector.domain.organization import CategoryGroup, HostCount, OrganizedUrl, ParameterCount
from url_collector.domain.result import CollectionPlan, CollectionResult, ExportReport
from url_collector.domain.text import printable
from url_collector.domain.urls import MAX_URL_LENGTH
from url_collector.reports.presentation import budgeted, observations, status, traffic

SCHEMA_VERSION = 1
ITEM_OVERHEAD = 16
URLS_BUDGET = 380_000
INTERESTING_BUDGET = 140_000
EXAMPLES_BUDGET = 90_000
HOSTS_BUDGET = 90_000
PARAMETERS_BUDGET = 60_000
MAX_JSON_ITEMS = 2_000
MAX_EXAMPLES = 20


def plan_document(plan: CollectionPlan) -> dict[str, Any]:
    return {
        "sources": [{"kind": source.kind.value, "location": printable(source.location)} for source in plan.sources],
        "traffic": "passive-third-party" if plan.uses_network else "none",
        "traffic_description": traffic(plan),
        "limits": {
            "max_input_bytes": plan.max_input_bytes,
            "max_urls": plan.max_urls,
            "max_url_length": MAX_URL_LENGTH,
            "wayback_lines": plan.wayback_limit,
            "wayback_timeout_seconds": plan.wayback_timeout,
        },
        "export_dir": printable(str(plan.export_dir)) if plan.export_dir is not None else None,
        "notes": list(plan.notes),
    }


def result_document(result: CollectionResult) -> dict[str, Any]:
    organization = result.organization
    hosts = budgeted(organization.hosts, _host_size, HOSTS_BUDGET, MAX_JSON_ITEMS)
    parameters = budgeted(organization.parameters, _parameter_size, PARAMETERS_BUDGET, MAX_JSON_ITEMS)
    interesting = budgeted(organization.interesting, _entry_size, INTERESTING_BUDGET, MAX_JSON_ITEMS)
    urls = budgeted(organization.urls, _url_size, URLS_BUDGET, len(organization.urls))
    return {
        **_header(result.plan),
        "status": status(result),
        "started_at": result.started_at.isoformat(),
        "finished_at": result.finished_at.isoformat(),
        "duration_seconds": round(result.duration_seconds, 3),
        "plan": plan_document(result.plan),
        "sources": [
            {
                "kind": report.kind.value,
                "location": printable(report.location),
                "status": report.status.value,
                "candidates": report.candidates,
                "accepted": report.accepted,
                "detail": printable(report.detail) or None,
            }
            for report in result.sources
        ],
        "counts": _counts(result),
        "hosts": [{"host": item.host, "urls": item.count} for item in hosts],
        "unlisted_hosts": len(organization.hosts) - len(hosts),
        "categories": _categories(organization.categories),
        "parameters": [_parameter(item) for item in parameters],
        "unlisted_parameters": len(organization.parameters) - len(parameters),
        "sensitive_parameters": [
            {"name": item.name, "count": item.count}
            for item in budgeted(organization.sensitive_parameters, _parameter_size, PARAMETERS_BUDGET, MAX_JSON_ITEMS)
        ],
        "interesting": [_interesting(entry) for entry in interesting],
        "unlisted_interesting": len(organization.interesting) - len(interesting),
        "urls": urls,
        "unlisted_urls": len(organization.urls) - len(urls),
        "export": _export(result.export),
        "observations": list(observations(result)),
    }


def render_json(result: CollectionResult) -> str:
    return _dump(result_document(result))


def render_plan_json(plan: CollectionPlan) -> str:
    return _dump({**_header(plan), "plan": plan_document(plan)})


def _header(plan: CollectionPlan) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": {"id": TOOL_ID, "version": TOOL_VERSION},
        "scope": {
            "domain": plan.scope.domain if plan.scope is not None else None,
            "include_subdomains": plan.scope.include_subdomains if plan.scope is not None else False,
        },
    }


def _counts(result: CollectionResult) -> dict[str, int]:
    intake = result.intake
    organization = result.organization
    return {
        "candidates": intake.candidates,
        "unique": len(organization.entries),
        "hosts": len(organization.hosts),
        **{reason.value: intake.count(reason) for reason in Discard},
        "credentials_removed": intake.credentials_removed,
        "masked_urls": organization.masked_urls,
        "interesting": len(organization.interesting),
        "parameters": len(organization.parameters),
        "sensitive_parameters": len(organization.sensitive_parameters),
    }


def _categories(groups: tuple[CategoryGroup, ...]) -> list[dict[str, Any]]:
    remaining = EXAMPLES_BUDGET
    documents: list[dict[str, Any]] = []
    for group in groups:
        examples = budgeted(group.urls, _url_size, remaining, MAX_EXAMPLES)
        remaining -= sum(_url_size(url) for url in examples)
        documents.append(
            {
                "category": group.category.value,
                "label": group.category.label,
                "count": group.count,
                "examples": examples,
            }
        )
    return documents


def _parameter(item: ParameterCount) -> dict[str, Any]:
    return {"name": item.name, "count": item.count, "sensitive": item.sensitive}


def _interesting(entry: OrganizedUrl) -> dict[str, Any]:
    return {
        "url": entry.url,
        "category": entry.category.value,
        "reasons": [interest.value for interest in entry.interests],
    }


def _export(export: ExportReport | None) -> dict[str, Any] | None:
    if export is None:
        return None
    return {"path": printable(export.path) or None, "urls": export.urls, "error": printable(export.error) or None}


def _url_size(url: str) -> int:
    return len(url) + ITEM_OVERHEAD


def _host_size(item: HostCount) -> int:
    return len(item.host) + 2 * ITEM_OVERHEAD


def _parameter_size(item: ParameterCount) -> int:
    return 2 * len(item.name) + 4 * ITEM_OVERHEAD


def _entry_size(entry: OrganizedUrl) -> int:
    return len(entry.url) + 4 * ITEM_OVERHEAD + sum(len(interest.value) + 4 for interest in entry.interests)


def _dump(document: dict[str, Any]) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"

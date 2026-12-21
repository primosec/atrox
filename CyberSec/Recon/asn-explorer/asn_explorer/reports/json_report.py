from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from asn_explorer import TOOL_ID, TOOL_VERSION
from asn_explorer.domain.registry import RegistryRecord
from asn_explorer.domain.result import ExplorationResult, PlannedQuery
from asn_explorer.domain.routing import IpOrigin, NeighbourPosition, NeighbourReport, PrefixReport, RoutingOverview
from asn_explorer.domain.target import ExplorationTarget

SCHEMA_VERSION = 1


def result_document(result: ExplorationResult, *, max_prefixes: int, max_neighbours: int) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": {"id": TOOL_ID, "version": TOOL_VERSION},
        "target": target_entry(result.target),
        "status": _status(result),
        "asn": result.asn,
        "started_at": result.started_at.isoformat(),
        "finished_at": result.finished_at.isoformat(),
        "duration_seconds": round(result.duration_seconds, 3),
        "plan": [plan_entry(query) for query in result.plan],
        "origin": None if result.origin is None else origin_entry(result.origin),
        "registry": None if result.registry is None else registry_entry(result.registry),
        "routing": None if result.overview is None else overview_entry(result.overview),
        "prefixes": None if result.prefixes is None else prefixes_entry(result.prefixes, max_prefixes),
        "neighbours": None if result.neighbours is None else neighbours_entry(result.neighbours, max_neighbours),
        "skipped": [section.value for section in result.skipped],
        "errors": [{"section": error.section.value, "message": error.message} for error in result.errors],
        "notes": list(result.notes),
        "sources": [{"name": source.name, "url": source.url} for source in result.sources],
    }


def target_entry(target: ExplorationTarget) -> dict[str, Any]:
    return {"kind": target.kind.value, "value": target.label, "asn": target.asn, "address": target.address or None}


def plan_entry(query: PlannedQuery) -> dict[str, str]:
    return {
        "section": query.section.value,
        "source": query.source,
        "destination": query.destination,
        "description": query.description,
        "traffic": query.traffic,
    }


def origin_entry(origin: IpOrigin) -> dict[str, Any]:
    return {"address": origin.address, "prefix": origin.prefix or None, "asns": list(origin.asns)}


def registry_entry(record: RegistryRecord) -> dict[str, Any]:
    return {
        "registry": record.registry,
        "rdap_url": record.rdap_url,
        "handle": record.handle or None,
        "name": record.name or None,
        "organization": record.organization or None,
        "description": record.description or None,
        "country": record.country or None,
        "asn_range": None if record.first_asn is None else [record.first_asn, record.last_asn],
        "allocation": record.allocation or None,
        "statuses": list(record.statuses),
        "registered_at": record.registered_at.isoformat() if record.registered_at else None,
        "last_changed_at": record.last_changed_at.isoformat() if record.last_changed_at else None,
        "abuse_emails": list(record.abuse_emails),
        "whois_server": record.whois_server or None,
    }


def overview_entry(overview: RoutingOverview) -> dict[str, Any]:
    return {"holder": overview.holder or None, "announced": overview.announced, "block": overview.block or None}


def prefixes_entry(report: PrefixReport, limit: int) -> dict[str, Any]:
    return {
        "window": {
            "start": report.window_start or None,
            "end": report.window_end or None,
            "data_end": report.data_end or None,
        },
        "total": len(report.prefixes),
        "ipv4": len(report.ipv4),
        "ipv6": len(report.ipv6),
        "ipv4_addresses": report.ipv4_addresses,
        "ipv6_slash48": report.ipv6_slash48,
        "withdrawn": len(report.withdrawn),
        "discarded": report.discarded,
        "truncated": report.truncated,
        "listed": [{"prefix": item.text, "active": item.active} for item in report.prefixes[:limit]],
    }


def neighbours_entry(report: NeighbourReport, limit: int) -> dict[str, Any]:
    return {
        "window_end": report.window_end or None,
        "total": len(report.neighbours),
        "counts": {position.value: report.count(position) for position in NeighbourPosition},
        "discarded": report.discarded,
        "listed": [
            {
                "asn": item.asn,
                "position": item.position.value,
                "power": item.power,
                "ipv4_peers": item.ipv4_peers,
                "ipv6_peers": item.ipv6_peers,
            }
            for item in report.neighbours[:limit]
        ],
    }


def render_json(result: ExplorationResult, *, max_prefixes: int, max_neighbours: int) -> str:
    document = result_document(result, max_prefixes=max_prefixes, max_neighbours=max_neighbours)
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


def render_plan_json(target: ExplorationTarget, plan: Sequence[PlannedQuery]) -> str:
    document = {
        "schema_version": SCHEMA_VERSION,
        "tool": {"id": TOOL_ID, "version": TOOL_VERSION},
        "target": target_entry(target),
        "plan": [plan_entry(query) for query in plan],
    }
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


def _status(result: ExplorationResult) -> str:
    if not result.succeeded:
        return "failed"
    return "partial" if result.partial else "ok"

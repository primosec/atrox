from __future__ import annotations

import json
from typing import Any

from port_inventory import TOOL_ID, TOOL_VERSION
from port_inventory.domain.ports import describe_ports
from port_inventory.domain.result import InventoryResult, OpenPort, ScanPlan
from port_inventory.reports.presentation import ACTIVE_TRAFFIC, hidden_ports, listed_ports, observations, status

SCHEMA_VERSION = 1


def plan_document(plan: ScanPlan) -> dict[str, Any]:
    return {
        "scope": plan.scope.value if plan.scope else None,
        "traffic": ACTIVE_TRAFFIC,
        "method": "tcp-connect",
        "hosts": plan.host_count,
        "ports": describe_ports(plan.ports),
        "port_count": len(plan.ports),
        "ports_origin": plan.ports_origin,
        "connections": plan.probes,
        "rate_per_second": plan.rate,
        "workers": plan.workers,
        "timeout_ms": round(plan.timeout * 1_000),
        "banner": plan.banner,
        "estimated_seconds": {"minimum": round(plan.minimum_seconds, 1), "maximum": round(plan.maximum_seconds, 1)},
        "notes": list(plan.notes),
    }


def result_document(result: InventoryResult) -> dict[str, Any]:
    return {
        **_header(result.plan),
        "status": status(result),
        "started_at": result.started_at.isoformat(),
        "finished_at": result.finished_at.isoformat(),
        "duration_seconds": round(result.duration_seconds, 3),
        "plan": plan_document(result.plan),
        "connections": {"planned": result.plan.probes, "tested": result.tested, "untested": result.untested},
        "open_ports": result.open_count,
        "unlisted_open_ports": hidden_ports(result),
        "silent_hosts": result.plan.host_count - len(result.responding_hosts),
        "hosts": [
            {
                "address": host.address,
                "open": [_port(item) for item in ports],
                "closed": host.closed,
                "filtered": host.filtered,
                "unreachable": host.unreachable,
                "failed": host.failed,
            }
            for host, ports in listed_ports(result)
        ],
        "observations": list(observations(result)),
    }


def render_json(result: InventoryResult) -> str:
    return _dump(result_document(result))


def render_plan_json(plan: ScanPlan) -> str:
    return _dump({**_header(plan), "plan": plan_document(plan)})


def _header(plan: ScanPlan) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": {"id": TOOL_ID, "version": TOOL_VERSION},
        "target": {
            "kind": plan.target.kind.value,
            "value": plan.target.label,
            "address": str(plan.target.address) if plan.target.address else None,
        },
    }


def _port(item: OpenPort) -> dict[str, Any]:
    return {
        "port": item.port,
        "service": item.service.name if item.service else None,
        "attention": item.attention or None,
        "banner": item.banner or None,
    }


def _dump(document: dict[str, Any]) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"

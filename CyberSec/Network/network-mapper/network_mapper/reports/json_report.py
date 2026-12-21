from __future__ import annotations

import json
from typing import Any

from network_mapper import TOOL_ID, TOOL_VERSION
from network_mapper.domain.result import ActiveHost, MapPlan, MapResult
from network_mapper.domain.scope import SCOPE_LABEL
from network_mapper.reports.presentation import ACTIVE_TRAFFIC, local_in_target, observations, services, status

SCHEMA_VERSION = 1
THIS_COMPUTER_MARKER = "this-computer"
GATEWAY_MARKER = "default-gateway"


def plan_document(plan: MapPlan) -> dict[str, Any]:
    return {
        "scope": SCOPE_LABEL,
        "traffic": ACTIVE_TRAFFIC,
        "method": "tcp-connect+arp-cache",
        "networks": [str(network) for network in plan.target.networks],
        "hosts": plan.host_count,
        "ports": list(plan.ports),
        "connections": plan.probes,
        "rate_per_second": plan.rate,
        "workers": plan.workers,
        "timeout_ms": round(plan.timeout * 1_000),
        "names": plan.names,
        "budget_seconds": plan.budget,
        "estimated_seconds": {"minimum": round(plan.minimum_seconds, 1), "maximum": round(plan.maximum_seconds, 1)},
        "notes": list(plan.notes),
    }


def result_document(result: MapResult) -> dict[str, Any]:
    return {
        **_header(result.plan),
        "status": status(result),
        "started_at": result.started_at.isoformat(),
        "finished_at": result.finished_at.isoformat(),
        "duration_seconds": round(result.duration_seconds, 3),
        "plan": plan_document(result.plan),
        "connections": {
            "planned": result.plan.probes,
            "tested": result.tested,
            "untested": result.untested,
            "failed": result.failed,
        },
        "environment": {
            "arp_cache": result.arp_available,
            "default_gateways": [str(gateway) for gateway in result.gateways],
            "this_computer": [str(address) for address in local_in_target(result)],
        },
        "active_hosts": len(result.hosts),
        "only_arp_hosts": result.only_arp_count,
        "hosts": [_host(host) for host in result.hosts],
        "observations": list(observations(result)),
    }


def render_json(result: MapResult) -> str:
    return _dump(result_document(result))


def render_plan_json(plan: MapPlan) -> str:
    return _dump({**_header(plan), "plan": plan_document(plan)})


def _header(plan: MapPlan) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "tool": {"id": TOOL_ID, "version": TOOL_VERSION},
        "target": {
            "kind": plan.target.kind.value,
            "value": plan.target.label,
            "networks": [str(network) for network in plan.target.networks],
        },
    }


def _host(host: ActiveHost) -> dict[str, Any]:
    hardware = host.hardware
    return {
        "address": str(host.address),
        "evidence": {
            "open_ports": list(host.open_ports),
            "refused_ports": list(host.refused_ports),
            "arp": host.via_arp,
        },
        "services": list(services(host)),
        "mac": hardware.mac if hardware is not None else None,
        "mac_kind": hardware.mac_kind.value if hardware is not None else None,
        "vendor": hardware.vendor.name if hardware is not None and hardware.vendor is not None else None,
        "device_kind": hardware.vendor.kind.value if hardware is not None and hardware.vendor is not None else None,
        "hardware_label": hardware.label if hardware is not None else None,
        "name": host.name or None,
        "markers": _markers(host),
    }


def _markers(host: ActiveHost) -> list[str]:
    found: list[str] = []
    if host.this_computer:
        found.append(THIS_COMPUTER_MARKER)
    if host.gateway:
        found.append(GATEWAY_MARKER)
    return found


def _dump(document: dict[str, Any]) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"

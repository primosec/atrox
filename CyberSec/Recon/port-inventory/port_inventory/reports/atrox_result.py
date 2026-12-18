from __future__ import annotations

import json
import os
from pathlib import Path

from port_inventory.domain.result import InventoryResult
from port_inventory.reports.presentation import (
    authority,
    listed_ports,
    number,
    observations,
    scope_label,
    status_label,
)

RESULT_FILE_VARIABLE = "ATROX_RESULT_FILE"
MAX_VALUE_LENGTH = 2_000
ELLIPSIS = "..."
RESULT_FILE_MODE = 0o600


def result_fields(result: InventoryResult) -> dict[str, object]:
    plan = result.plan
    listed = [(host.address, item) for host, ports in listed_ports(result) for item in ports]
    fields: dict[str, object] = {
        "Alvo": plan.target.label,
        "Escopo": scope_label(plan),
        "Situação": status_label(result),
        "Hosts que responderam": f"{number(len(result.responding_hosts))} de {number(plan.host_count)}",
        "Conexões testadas": f"{number(result.tested)} de {number(plan.probes)}",
        "Portas abertas": result.open_count,
    }
    optional = {
        "Abertas": ", ".join(f"{authority(address, item.port)} {item.service_name}" for address, item in listed),
        "Pontos de atenção": "; ".join(
            f"{authority(address, item.port)} {item.service_name}: {item.attention}"
            for address, item in listed
            if item.attention
        ),
        "Banners": "; ".join(
            f"{authority(address, item.port)} {item.banner}" for address, item in listed if item.banner
        ),
        "Observações": "; ".join(observations(result)),
    }
    fields.update({label: _limit(value) for label, value in optional.items() if value})
    return fields


def write_result_file(result: InventoryResult, path: Path) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, RESULT_FILE_MODE)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(result_fields(result), stream, ensure_ascii=False)


def _limit(value: str) -> str:
    if len(value) <= MAX_VALUE_LENGTH:
        return value
    return value[: MAX_VALUE_LENGTH - len(ELLIPSIS)] + ELLIPSIS

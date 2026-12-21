from __future__ import annotations

import json
import os
from pathlib import Path

from network_mapper.domain.result import MapResult
from network_mapper.reports.presentation import (
    active_label,
    describe_host,
    hardware_summary,
    local_in_target,
    networks_text,
    number,
    observations,
    status_label,
)

RESULT_FILE_VARIABLE = "ATROX_RESULT_FILE"
MAX_VALUE_LENGTH = 2_000
ELLIPSIS = "..."
RESULT_FILE_MODE = 0o600


def result_fields(result: MapResult) -> dict[str, object]:
    plan = result.plan
    fields: dict[str, object] = {
        "Alvo": plan.target.label,
        "Redes": _limit(networks_text(plan)),
        "Situação": status_label(result),
        "Hosts ativos": active_label(result),
        "Conexões testadas": f"{number(result.tested)} de {number(plan.probes)}",
        "Quantidade de ativos": len(result.hosts),
    }
    optional = {
        "Gateway padrão": ", ".join(str(gateway) for gateway in result.gateways),
        "Este computador": ", ".join(str(address) for address in local_in_target(result)),
        "Ativos": "; ".join(describe_host(host) for host in result.hosts),
        "Fabricantes ou tipos": hardware_summary(result),
        "Nomes": "; ".join(f"{host.address} {host.name}" for host in result.hosts if host.name),
        "Observações": "; ".join(observations(result)),
    }
    fields.update({label: _limit(value) for label, value in optional.items() if value})
    return fields


def write_result_file(result: MapResult, path: Path) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, RESULT_FILE_MODE)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(result_fields(result), stream, ensure_ascii=False)


def _limit(value: str) -> str:
    if len(value) <= MAX_VALUE_LENGTH:
        return value
    return value[: MAX_VALUE_LENGTH - len(ELLIPSIS)] + ELLIPSIS

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from atrox_recon import TOOL_NAME, TOOL_VERSION
from atrox_recon.domain.modules import PlannedQuery, TrafficClass
from atrox_recon.domain.target import Target
from atrox_recon.domain.text import printable
from atrox_recon.reports.serialization import to_plain

MAX_LINE_LENGTH = 2_048


def render_plan(target: Target, plan: Sequence[PlannedQuery]) -> str:
    lines = [
        f"{TOOL_NAME} {TOOL_VERSION}",
        f"Alvo: {target.display} ({target.kind.label})",
        "Consultas planejadas:",
    ]
    lines.extend(
        f"  [{query.traffic.label}] {query.module.label}: {query.description} | destino: {query.destination}"
        for query in plan
    )
    active = [query.module.label for query in plan if query.traffic is TrafficClass.ACTIVE]
    if active:
        lines.append(f"Consultas ATIVAS ao alvo solicitadas: {', '.join(active)}. Use somente com autorização.")
    else:
        lines.append("Nenhuma consulta ativa ao alvo foi solicitada.")
    return "\n".join(printable(line, MAX_LINE_LENGTH) for line in lines) + "\n"


def render_plan_json(target: Target, plan: Sequence[PlannedQuery]) -> str:
    document = {"tool": TOOL_NAME, "version": TOOL_VERSION, "target": to_plain(target), "plan": to_plain(list(plan))}
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


def render_report_paths(paths: Sequence[Path]) -> str:
    if not paths:
        return ""
    return "Relatórios gravados:\n" + "".join(f"  {path}\n" for path in paths)

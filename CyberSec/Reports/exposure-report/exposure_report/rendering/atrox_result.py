from __future__ import annotations

import json
import os
from pathlib import Path

from exposure_report.domain.report import ExposureReport
from exposure_report.domain.text import printable
from exposure_report.rendering.presentation import (
    asset_summary,
    observations,
    severity_summary,
    skip_summary,
    source_labels,
    stale_summary,
    status_label,
    tools_summary,
)

RESULT_FILE_VARIABLE = "ATROX_RESULT_FILE"
MAX_VALUE_LENGTH = 2_000
MAX_NAME_LENGTH = 64
MAX_LISTED = 10
RESULT_FILE_MODE = 0o600


def result_fields(report: ExposureReport) -> dict[str, object]:
    fields: dict[str, object] = {
        "Situação": status_label(report),
        "Fontes reconhecidas": len(report.sources),
        "Ferramentas": tools_summary(report),
        "Ativos": f"{len(report.inventory.entries)} ({asset_summary(report)})",
        "Achados por severidade": severity_summary(report),
        "Severidade mínima": report.plan.min_severity.label,
        "Resultados antigos": stale_summary(report),
        "Tráfego": "nenhum",
    }
    optional = {
        "Arquivos ignorados": skip_summary(report.skipped) if report.skipped else "",
        "Principais achados": "; ".join(
            f"[{finding.severity.label}] {printable(finding.title, 160)} em {printable(finding.asset, 100)} "
            f"({source_labels(report, finding.sources)})"
            for finding in report.visible_findings[:MAX_LISTED]
        ),
        "Relatório Markdown": _written(report),
        "Observações": "; ".join(printable(note, 300) for note in observations(report)),
    }
    fields.update({label: _limit(value) for label, value in optional.items() if value})
    return {
        printable(label, MAX_NAME_LENGTH): _limit(value) if isinstance(value, str) else value
        for label, value in fields.items()
    }


def write_result_file(report: ExposureReport, path: Path) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, RESULT_FILE_MODE)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(result_fields(report), stream, ensure_ascii=False)


def _written(report: ExposureReport) -> str:
    written = report.written
    if written is None or not written.succeeded:
        return ""
    return f"{printable(written.path, 400)} ({written.size} bytes)"


def _limit(value: str) -> str:
    return printable(value, MAX_VALUE_LENGTH)

from __future__ import annotations

import json
import os
from pathlib import Path

from url_collector.domain.result import CollectionResult
from url_collector.domain.text import printable
from url_collector.reports.presentation import (
    discard_summary,
    display_url,
    number,
    observations,
    reasons,
    scope_label,
    source_summary,
    status_label,
    traffic,
)

RESULT_FILE_VARIABLE = "ATROX_RESULT_FILE"
MAX_VALUE_LENGTH = 2_000
MAX_LISTED = 15
ELLIPSIS = "..."
RESULT_FILE_MODE = 0o600
FIELD_URL_LENGTH = 160


def result_fields(result: CollectionResult) -> dict[str, object]:
    organization = result.organization
    fields: dict[str, object] = {
        "Escopo": scope_label(result.plan),
        "Situação": status_label(result),
        "Tráfego": traffic(result.plan),
        "Fontes": _limit("; ".join(source_summary(report) for report in result.sources)),
        "URLs únicas": len(organization.entries),
        "Hosts": len(organization.hosts),
        "Caminhos de interesse": len(organization.interesting),
    }
    optional = {
        "Descartadas": discard_summary(result.intake),
        "Principais hosts": ", ".join(f"{item.host} ({item.count})" for item in organization.hosts[:MAX_LISTED]),
        "Por tipo de arquivo": ", ".join(f"{group.category.label} {group.count}" for group in organization.categories),
        "Interesse por motivo": ", ".join(
            f"{interest.label} {total}" for interest, total in organization.interest_counts()
        ),
        "Exemplos de interesse": "; ".join(
            f"{display_url(entry.url, FIELD_URL_LENGTH)} [{reasons(entry)}]"
            for entry in organization.interesting[:MAX_LISTED]
        ),
        "Parâmetros mais comuns": ", ".join(
            f"{item.name} ({item.count})" for item in organization.parameters[:MAX_LISTED]
        ),
        "Parâmetros sensíveis (valores ocultos)": ", ".join(
            f"{item.name} ({item.count})" for item in organization.sensitive_parameters[:MAX_LISTED]
        ),
        "Lista exportada": _exported(result),
        "Observações": "; ".join(observations(result)),
    }
    fields.update({label: _limit(value) for label, value in optional.items() if value})
    return {printable(label, 64): value for label, value in fields.items()}


def write_result_file(result: CollectionResult, path: Path) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, RESULT_FILE_MODE)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(result_fields(result), stream, ensure_ascii=False)


def _exported(result: CollectionResult) -> str:
    export = result.export
    if export is None or not export.succeeded:
        return ""
    return f"{printable(export.path, 300)} ({number(export.urls)} URLs)"


def _limit(value: str) -> str:
    if len(value) <= MAX_VALUE_LENGTH:
        return value
    return value[: MAX_VALUE_LENGTH - len(ELLIPSIS)] + ELLIPSIS

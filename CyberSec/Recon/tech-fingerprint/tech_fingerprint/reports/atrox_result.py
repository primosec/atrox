from __future__ import annotations

import json
import os
from pathlib import Path

from tech_fingerprint.domain.result import FingerprintResult
from tech_fingerprint.domain.signatures import Category

RESULT_FILE_VARIABLE = "ATROX_RESULT_FILE"
MAX_VALUE_LENGTH = 2_000
ELLIPSIS = "..."
RESULT_FILE_MODE = 0o600


def result_fields(result: FingerprintResult) -> dict[str, object]:
    fields: dict[str, object] = {"Alvo": result.target.url}
    page = result.page
    if page is None:
        fields["Situação"] = "página não obtida"
        fields["Erro"] = _limit("; ".join(result.errors))
        return fields
    fields["URL final"] = page.final_url
    fields["Status HTTP"] = page.status
    fields["Tecnologias identificadas"] = len(result.detections)
    for category in Category:
        labels = [detection.label for detection in result.detections if detection.category is category]
        if labels:
            fields[category.label] = _limit(", ".join(labels))
    if result.exposed_versions:
        fields["Versões expostas"] = _limit(", ".join(detection.label for detection in result.exposed_versions))
    if result.declarations:
        fields["Declarações não identificadas"] = _limit("; ".join(item.describe for item in result.declarations))
    if page.tls_verified is False:
        fields["Certificado TLS"] = "não validado (--tls-no-verify)"
    if page.notes:
        fields["Observações"] = _limit("; ".join(page.notes))
    return fields


def write_result_file(result: FingerprintResult, path: Path) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, RESULT_FILE_MODE)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(result_fields(result), stream, ensure_ascii=False)


def _limit(value: str) -> str:
    if len(value) <= MAX_VALUE_LENGTH:
        return value
    return value[: MAX_VALUE_LENGTH - len(ELLIPSIS)] + ELLIPSIS

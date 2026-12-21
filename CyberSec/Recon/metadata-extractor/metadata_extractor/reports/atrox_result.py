from __future__ import annotations

import json
import os
from pathlib import Path

from metadata_extractor.domain.fields import FieldKind
from metadata_extractor.domain.report import ExtractionResult
from metadata_extractor.domain.text import shorten
from metadata_extractor.reports.presentation import (
    findings_label,
    mismatches,
    number,
    observations,
    severity_counts,
    status_label,
    target_label,
    types_label,
    unique_values,
    with_findings,
    with_metadata,
)

RESULT_FILE_VARIABLE = "ATROX_RESULT_FILE"
MAX_VALUE_LENGTH = 2_000
RESULT_FILE_MODE = 0o600
HIDDEN_KINDS = frozenset({FieldKind.COMMENT, FieldKind.REVISION, FieldKind.HIDDEN, FieldKind.EMBEDDED})
AGGREGATED: tuple[tuple[str, frozenset[FieldKind]], ...] = (
    ("Pessoas e organizações", frozenset({FieldKind.PERSON, FieldKind.ORGANIZATION})),
    ("Usuários e máquinas", frozenset({FieldKind.USER, FieldKind.MACHINE})),
    ("Números de série", frozenset({FieldKind.SERIAL})),
    ("Caminhos internos", frozenset({FieldKind.PATH})),
    ("Locais declarados", frozenset({FieldKind.PLACE})),
    ("Dispositivos", frozenset({FieldKind.DEVICE})),
    ("Software", frozenset({FieldKind.SOFTWARE})),
)


def result_fields(result: ExtractionResult) -> dict[str, object]:
    fields: dict[str, object] = {
        "Alvo": shorten(target_label(result.plan), MAX_VALUE_LENGTH),
        "Situação": status_label(result),
        "Arquivos lidos": f"{number(result.read_count)} de {number(len(result.plan.files))}",
        "Com metadados": with_metadata(result),
        "Com pontos de atenção": with_findings(result),
        "Pontos de atenção": findings_label(severity_counts(result)),
    }
    optional: dict[str, str] = {
        "Coordenadas GPS": "; ".join(
            f"{item.display}: {position.label}" for item in result.files for position in item.positions
        ),
        **{label: "; ".join(unique_values(result, kinds)) for label, kinds in AGGREGATED},
        "Comentários, revisões e conteúdo oculto": "; ".join(
            f"{item.display}: {field.label}: {field.value}"
            for item in result.files
            for field in item.fields
            if field.kind in HIDDEN_KINDS
        ),
        "Extensão diferente do conteúdo": "; ".join(
            f"{item.display} ({item.detected.label})" for item in mismatches(result)
        ),
        "Tipos": types_label(result.files),
        "Observações": "; ".join(observations(result)),
    }
    fields.update({label: shorten(value, MAX_VALUE_LENGTH) for label, value in optional.items() if value})
    return fields


def write_result_file(result: ExtractionResult, path: Path) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, RESULT_FILE_MODE)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(result_fields(result), stream, ensure_ascii=False)

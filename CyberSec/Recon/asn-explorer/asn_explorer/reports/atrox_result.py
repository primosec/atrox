from __future__ import annotations

import json
import os
from pathlib import Path

from asn_explorer.domain.asn import format_asn
from asn_explorer.domain.result import ExplorationResult
from asn_explorer.reports.presentation import (
    address_summary,
    asn_label,
    date,
    neighbour_summary,
    prefix_label,
    prefix_summary,
    yes_no,
)

RESULT_FILE_VARIABLE = "ATROX_RESULT_FILE"
MAX_VALUE_LENGTH = 2_000
ELLIPSIS = "..."
RESULT_FILE_MODE = 0o600


def result_fields(result: ExplorationResult, *, max_prefixes: int, max_neighbours: int) -> dict[str, object]:
    fields: dict[str, object] = {"Alvo": result.target.label}
    if result.origin is not None:
        fields["Prefixo do IP"] = result.origin.prefix or "não anunciado"
        fields["ASN de origem"] = ", ".join(format_asn(asn) for asn in result.origin.asns) or "nenhum"
    if result.asn is not None:
        fields["ASN"] = asn_label(result.asn)
    if not result.succeeded:
        fields["Situação"] = "nenhum dado obtido"
    _registry(fields, result)
    _routing(fields, result, max_prefixes, max_neighbours)
    if result.errors:
        fields["Erros"] = _limit("; ".join(error.describe for error in result.errors))
    if result.notes:
        fields["Observações"] = _limit("; ".join(result.notes))
    return fields


def write_result_file(result: ExplorationResult, path: Path, *, max_prefixes: int, max_neighbours: int) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, RESULT_FILE_MODE)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        json.dump(
            result_fields(result, max_prefixes=max_prefixes, max_neighbours=max_neighbours),
            stream,
            ensure_ascii=False,
        )


def _registry(fields: dict[str, object], result: ExplorationResult) -> None:
    record = result.registry
    if record is None:
        return
    candidates = {
        "Nome": record.name,
        "Organização": record.organization,
        "Descrição do registro": record.description,
        "País": record.country,
        "Registro regional": record.registry,
        "Registrado em": date(record.registered_at),
        "Última alteração": date(record.last_changed_at),
        "Contato de abuso": ", ".join(record.abuse_emails),
    }
    fields.update({label: _limit(value) for label, value in candidates.items() if value})


def _routing(fields: dict[str, object], result: ExplorationResult, max_prefixes: int, max_neighbours: int) -> None:
    if result.overview is not None:
        if result.overview.holder:
            fields["Detentor (BGP)"] = _limit(result.overview.holder)
        fields["Anunciado no BGP"] = yes_no(result.overview.announced)
    if result.prefixes is not None:
        report = result.prefixes
        fields["Prefixos anunciados"] = prefix_summary(report)
        fields["Espaço anunciado"] = address_summary(report)
        if report.withdrawn:
            fields["Retirados no período"] = len(report.withdrawn)
        if max_prefixes and report.prefixes:
            fields["Prefixos"] = _limit(", ".join(prefix_label(item) for item in report.prefixes[:max_prefixes]))
    if result.neighbours is not None:
        report_neighbours = result.neighbours
        fields["Vizinhos BGP"] = neighbour_summary(report_neighbours)
        listed = report_neighbours.neighbours[:max_neighbours]
        if listed:
            fields["Principais vizinhos"] = _limit(
                ", ".join(f"{format_asn(item.asn)} ({item.position.short_label})" for item in listed)
            )
    if result.skipped:
        fields["Roteamento"] = "não consultado (--registry-only)"


def _limit(value: str) -> str:
    if len(value) <= MAX_VALUE_LENGTH:
        return value
    return value[: MAX_VALUE_LENGTH - len(ELLIPSIS)] + ELLIPSIS

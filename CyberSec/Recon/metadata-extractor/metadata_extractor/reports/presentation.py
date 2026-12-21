from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from metadata_extractor.domain.fields import FieldKind
from metadata_extractor.domain.file_types import FileType, expected_type
from metadata_extractor.domain.privacy import Severity
from metadata_extractor.domain.report import ExtractionPlan, ExtractionResult, FileReport, FileStatus, PlannedFile

DETAIL_BUDGET_BYTES = 600_000
NO_TRAFFIC = "nenhum, somente leitura de arquivos locais"
READ_ONLY = "Nenhum arquivo é alterado. Links simbólicos nunca são seguidos."
MEBIBYTE = 1_024 * 1_024


def number(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def size_label(size: int) -> str:
    if size < 1_024:
        return f"{number(size)} bytes"
    if size < MEBIBYTE:
        return f"{number(size)} bytes ({size / 1_024:.1f} KiB)"
    return f"{number(size)} bytes ({size / MEBIBYTE:.1f} MiB)"


def duration(seconds: float) -> str:
    return "menos de 1 s" if seconds < 1 else f"{seconds:.1f} s"


def target_label(plan: ExtractionPlan) -> str:
    return f"{plan.target_display} ({plan.kind.label})"


def limits_label(plan: ExtractionPlan) -> str:
    limits = plan.limits
    return (
        f"até {number(limits.max_files)} arquivo(s), profundidade {limits.max_depth}, "
        f"{limits.max_size_bytes // MEBIBYTE} MiB por arquivo"
    )


def expected_label(item: PlannedFile) -> str:
    found = expected_type(item.extension)
    return f"pela extensão: {found.label}" if found else "extensão sem tipo conhecido"


def status(result: ExtractionResult) -> str:
    if result.interrupted:
        return "interrupted"
    if not result.succeeded:
        return "failed"
    return "partial" if result.unprocessed else "ok"


def status_label(result: ExtractionResult) -> str:
    return {
        "interrupted": "interrompido, resultado parcial",
        "failed": "nenhum arquivo pôde ser lido",
        "partial": "parcial, limite atingido antes do fim",
        "ok": "concluído",
    }[status(result)]


def findings_label(counts: dict[Severity, int]) -> str:
    return ", ".join(f"{number(counts[severity])} {severity.label}" for severity in Severity)


def severity_counts(result: ExtractionResult) -> dict[Severity, int]:
    return {severity: result.count(severity) for severity in Severity}


def type_counts(files: Iterable[FileReport]) -> dict[FileType, int]:
    counter = Counter(item.detected for item in files)
    return dict(sorted(counter.items(), key=lambda pair: (-pair[1], pair[0].value)))


def types_label(files: Iterable[FileReport]) -> str:
    return "; ".join(f"{file_type.label}: {number(count)}" for file_type, count in type_counts(files).items())


def with_metadata(result: ExtractionResult) -> int:
    return sum(1 for item in result.files if item.has_metadata)


def with_findings(result: ExtractionResult) -> int:
    return sum(1 for item in result.files if item.findings)


def mismatches(result: ExtractionResult) -> tuple[FileReport, ...]:
    return tuple(item for item in result.files if item.expected_type is not None)


def plan_observations(plan: ExtractionPlan) -> tuple[str, ...]:
    rows = [
        f"{number(count)} item(ns) ignorado(s): {reason.label}"
        for reason, count in plan.skipped_counts.items()
        if count
    ]
    if not plan.files:
        rows.append("Nenhum arquivo encontrado dentro dos limites")
    return tuple(rows)


def observations(result: ExtractionResult) -> tuple[str, ...]:
    rows = list(plan_observations(result.plan))
    pending = result.unprocessed
    limits = result.plan.limits
    if result.interrupted:
        rows.append(f"Execução interrompida: {number(pending)} arquivo(s) não processado(s)")
    elif result.out_of_time:
        rows.append(f"Tempo esgotado ({limits.budget_seconds:g} s): {number(pending)} arquivo(s) não processado(s)")
    elif result.out_of_bytes:
        total = limits.max_total_bytes // MEBIBYTE
        rows.append(f"Limite total de leitura ({total} MiB) atingido: {number(pending)} arquivo(s) não processado(s)")
    unreadable = sum(1 for item in result.files if item.status is FileStatus.UNREADABLE)
    if unreadable:
        rows.append(f"{number(unreadable)} arquivo(s) não puderam ser lidos")
    return tuple(rows)


def unique_values(result: ExtractionResult, kinds: frozenset[FieldKind]) -> tuple[str, ...]:
    values = (field.value for item in result.files for field in item.fields if field.kind in kinds)
    return tuple(dict.fromkeys(values))

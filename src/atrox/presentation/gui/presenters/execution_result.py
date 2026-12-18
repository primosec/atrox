from __future__ import annotations

from atrox.domain.entities import ExecutionRecord
from atrox.domain.value_objects import MAX_RESULT_BYTES, RESULT_FILE_VARIABLE, ResultStatus
from atrox.presentation.gui.presenters.formatting import format_bytes
from atrox.presentation.gui.presenters.key_value import KeyValue
from atrox.presentation.gui.theme import Level

RESULT_TITLE = "Resultado (produzido pela ferramenta)"
NO_FIELDS = "O resultado não contém campos."
TRUNCATED_NOTICE = "campos além do limite foram descartados"

_STATUS_LEVELS: dict[ResultStatus, Level] = {
    ResultStatus.NOT_DECLARED: Level.NEUTRAL,
    ResultStatus.CAPTURED: Level.SUCCESS,
    ResultStatus.EMPTY: Level.WARNING,
    ResultStatus.INVALID: Level.CRITICAL,
    ResultStatus.TOO_LARGE: Level.CRITICAL,
    ResultStatus.UNREADABLE: Level.CRITICAL,
}


def result_channel_text(declared: bool) -> str:
    if not declared:
        return "Não declarado no manifesto"
    return f"JSON em {RESULT_FILE_VARIABLE}, até {format_bytes(MAX_RESULT_BYTES)}"


def result_summary(record: ExecutionRecord) -> tuple[str, Level]:
    status = record.result_status
    if status is not ResultStatus.CAPTURED:
        return status.label, _STATUS_LEVELS[status]
    count = len(record.result_fields)
    text = f"{status.label}: {count} campo(s), exibidos como texto e com segredos mascarados"
    if record.result_truncated:
        return f"{text}; {TRUNCATED_NOTICE}", Level.WARNING
    return text, Level.SUCCESS


def result_rows(record: ExecutionRecord) -> list[KeyValue]:
    return [KeyValue(field.name, field.value) for field in record.result_fields]

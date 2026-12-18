from __future__ import annotations

import json
from dataclasses import dataclass

from atrox.domain.entities.execution import (
    MAX_RESULT_FIELD_NAME_LENGTH,
    MAX_RESULT_FIELD_VALUE_LENGTH,
    MAX_RESULT_FIELDS,
    ResultField,
)
from atrox.domain.services.text_sanitizer import shorten, strip_terminal_controls
from atrox.domain.value_objects import MAX_RESULT_BYTES, ResultStatus

UNREPRESENTABLE_VALUE = "[valor não representável]"


@dataclass(frozen=True, slots=True)
class ParsedResult:
    status: ResultStatus
    fields: tuple[ResultField, ...] = ()
    truncated: bool = False


def parse_result(raw: bytes | None, max_bytes: int = MAX_RESULT_BYTES) -> ParsedResult:
    if raw is None:
        return ParsedResult(ResultStatus.UNREADABLE)
    if len(raw) > max_bytes:
        return ParsedResult(ResultStatus.TOO_LARGE)
    if not raw.strip():
        return ParsedResult(ResultStatus.EMPTY)
    try:
        document = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return ParsedResult(ResultStatus.INVALID)
    if not isinstance(document, dict):
        return ParsedResult(ResultStatus.INVALID)
    entries = list(document.items())
    fields = tuple(
        field for field in (_field(str(name), value) for name, value in entries[:MAX_RESULT_FIELDS]) if field
    )
    return ParsedResult(ResultStatus.CAPTURED, fields, truncated=len(fields) < len(entries))


def _field(name: str, value: object) -> ResultField | None:
    clean_name = shorten(strip_terminal_controls(name).strip(), MAX_RESULT_FIELD_NAME_LENGTH)
    if not clean_name:
        return None
    clean_value = shorten(strip_terminal_controls(_as_text(value)), MAX_RESULT_FIELD_VALUE_LENGTH)
    return ResultField(clean_name, clean_value)


def _as_text(value: object) -> str:
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False, separators=(", ", ": "))
    except (ValueError, RecursionError):
        return UNREPRESENTABLE_VALUE

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from atrox.domain.entities import ExecutionRecord, ResultField
from atrox.domain.entities.execution import (
    MAX_RESULT_FIELD_NAME_LENGTH,
    MAX_RESULT_FIELD_VALUE_LENGTH,
    MAX_RESULT_FIELDS,
)
from atrox.domain.errors import DomainValidationError
from atrox.domain.services import parse_result
from atrox.domain.value_objects import MAX_RESULT_BYTES, ExecutionStatus, ResultStatus

pytestmark = pytest.mark.unit

STARTED = datetime(2026, 12, 17, 10, 0, tzinfo=UTC)


def _encoded(document: object) -> bytes:
    return json.dumps(document, ensure_ascii=False).encode("utf-8")


def test_flat_object_becomes_fields_in_declared_order() -> None:
    parsed = parse_result(_encoded({"SHA-256": "e3b0c442", "Comparação": "confere"}))

    assert parsed.status is ResultStatus.CAPTURED
    assert parsed.fields == (ResultField("SHA-256", "e3b0c442"), ResultField("Comparação", "confere"))
    assert not parsed.truncated


def test_non_string_values_are_rendered_as_json_text() -> None:
    parsed = parse_result(_encoded({"total": 3, "ok": True, "vazio": None, "itens": [1, "a"], "mapa": {"k": 1}}))

    assert [field.value for field in parsed.fields] == ["3", "true", "null", '[1, "a"]', '{"k": 1}']


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, ResultStatus.UNREADABLE),
        (b"", ResultStatus.EMPTY),
        (b"  \n\t", ResultStatus.EMPTY),
        (b"\xff\xfe{}", ResultStatus.INVALID),
        (b"{sem aspas: 1}", ResultStatus.INVALID),
        (b'["lista", "no", "topo"]', ResultStatus.INVALID),
        (b'"texto"', ResultStatus.INVALID),
        (b"[" * MAX_RESULT_BYTES, ResultStatus.INVALID),
        (b"1" * 5_000, ResultStatus.INVALID),
        (b" " * (MAX_RESULT_BYTES + 1), ResultStatus.TOO_LARGE),
    ],
)
def test_unusable_content_is_classified_without_fields(raw: bytes | None, expected: ResultStatus) -> None:
    parsed = parse_result(raw)

    assert parsed.status is expected
    assert parsed.fields == ()


def test_terminal_sequences_are_removed_from_names_and_values() -> None:
    parsed = parse_result(_encoded({"\x1b[31mHash\x1b[0m": "abc\x1b]0;titulo\x07\x00def"}))

    assert parsed.fields == (ResultField("Hash", "abcdef"),)


def test_long_names_and_values_are_shortened() -> None:
    parsed = parse_result(_encoded({"n" * 500: "v" * 50_000}))

    field = parsed.fields[0]
    assert len(field.name) == MAX_RESULT_FIELD_NAME_LENGTH
    assert len(field.value) == MAX_RESULT_FIELD_VALUE_LENGTH
    assert field.value.endswith("...")


def test_fields_beyond_limit_and_blank_names_are_dropped_and_flagged() -> None:
    document = {f"campo {index:02d}": str(index) for index in range(MAX_RESULT_FIELDS + 5)}

    parsed = parse_result(_encoded(document))
    blank = parse_result(_encoded({"   ": "x", "valido": "y"}))

    assert len(parsed.fields) == MAX_RESULT_FIELDS
    assert parsed.truncated
    assert blank.fields == (ResultField("valido", "y"),)
    assert blank.truncated


def test_empty_object_is_captured_without_fields() -> None:
    parsed = parse_result(b"{}")

    assert (parsed.status, parsed.fields, parsed.truncated) == (ResultStatus.CAPTURED, (), False)


@pytest.mark.parametrize(
    ("name", "value"),
    [("", "x"), ("n" * (MAX_RESULT_FIELD_NAME_LENGTH + 1), "x"), ("n", "v" * (MAX_RESULT_FIELD_VALUE_LENGTH + 1))],
)
def test_result_field_rejects_out_of_bounds_values(name: str, value: str) -> None:
    with pytest.raises(DomainValidationError):
        ResultField(name, value)


def test_record_rejects_fields_without_captured_result() -> None:
    with pytest.raises(DomainValidationError):
        ExecutionRecord(
            tool_id=1,
            profile_id=1,
            status=ExecutionStatus.SUCCEEDED,
            started_at=STARTED,
            result_status=ResultStatus.INVALID,
            result_fields=(ResultField("a", "b"),),
        )


def test_every_result_status_has_a_label() -> None:
    assert all(status.label for status in ResultStatus)

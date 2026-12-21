from __future__ import annotations

import codecs
import json

import pytest

from exposure_report.application.documents import RejectedDocumentError, load_document, nesting_depth
from exposure_report.application.recognition import recognize
from exposure_report.domain.sources import SkipReason
from exposure_report.readers.registry import default_readers
from tests import samples

MAX_DEPTH = 64


def _reason(raw: bytes) -> SkipReason:
    with pytest.raises(RejectedDocumentError) as caught:
        load_document(raw, max_depth=MAX_DEPTH)
    return caught.value.reason


def test_valid_object_is_loaded() -> None:
    document = load_document(json.dumps(samples.recon()).encode(), max_depth=MAX_DEPTH)

    assert document["tool"] == {"id": "recon.atrox_recon", "name": "ATROX Recon", "version": "0.1.0"}


def test_windows_redirection_encodings_are_accepted() -> None:
    text = json.dumps(samples.url_collector(), ensure_ascii=False)

    for raw in (codecs.BOM_UTF8 + text.encode(), text.encode("utf-16")):
        assert load_document(raw, max_depth=MAX_DEPTH)["status"] == "ok"


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        (b"{", SkipReason.INVALID_JSON),
        (b'{"a": NaN}', SkipReason.INVALID_JSON),
        (b'{"a": Infinity}', SkipReason.INVALID_JSON),
        (b'{"a": ' + b"9" * 5_000 + b"}", SkipReason.INVALID_JSON),
        (b"\xff\xfe\xfd", SkipReason.INVALID_JSON),
        (b"[1, 2]", SkipReason.NOT_OBJECT),
        (b'"texto"', SkipReason.NOT_OBJECT),
        (b'{"a": ' + b"[" * 100_000 + b"]" * 100_000 + b"}", SkipReason.TOO_DEEP),
        (b'{"a": ' + b"[" * 80 + b"]" * 80 + b"}", SkipReason.TOO_DEEP),
    ],
)
def test_hostile_or_broken_documents_are_rejected(raw: bytes, reason: SkipReason) -> None:
    assert _reason(raw) is reason


def test_nesting_depth_counts_objects_and_lists() -> None:
    assert nesting_depth({"a": [{"b": [1]}]}, 10) == 4
    assert nesting_depth({"a": 1}, 10) == 1


@pytest.mark.parametrize(
    ("document", "reason"),
    [
        (samples.tech_fingerprint_plan(), SkipReason.PLAN_ONLY),
        (samples.port_inventory_plan(), SkipReason.PLAN_ONLY),
        ({"schema_version": 1, "status": "ok"}, SkipReason.NO_TOOL),
        ({"schema_version": 1, "tool": {"id": "recon.outra"}, "status": "ok"}, SkipReason.UNKNOWN_TOOL),
        ({**samples.recon(), "schema_version": 2}, SkipReason.UNSUPPORTED_SCHEMA),
        ({**samples.recon(), "schema_version": True}, SkipReason.UNSUPPORTED_SCHEMA),
        (
            {key: value for key, value in samples.recon().items() if key != "schema_version"},
            SkipReason.UNSUPPORTED_SCHEMA,
        ),
        ({key: value for key, value in samples.recon().items() if key != "status"}, SkipReason.NO_STATUS),
    ],
)
def test_unrecognized_documents_are_skipped(document: dict[str, object], reason: SkipReason) -> None:
    with pytest.raises(RejectedDocumentError) as caught:
        recognize(document, default_readers())

    assert caught.value.reason is reason


def test_unknown_tool_id_is_shown_escaped() -> None:
    document = {"schema_version": 1, "tool": {"id": "x\x1b[31m"}, "status": "ok"}

    with pytest.raises(RejectedDocumentError) as caught:
        recognize(document, default_readers())

    assert caught.value.detail == "x\\x1b[31m"


def test_every_supported_tool_is_recognized() -> None:
    for name, builder in samples.ALL_SAMPLES.items():
        recognized = recognize(builder(), default_readers())
        assert recognized.schema_version == 1, name
        assert recognized.tool_version == "0.1.0"

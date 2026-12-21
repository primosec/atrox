from __future__ import annotations

import codecs
import json
from collections.abc import Mapping

from exposure_report.domain.errors import DocumentError
from exposure_report.domain.sources import SkipReason

ENCODINGS_BY_BOM = (
    (codecs.BOM_UTF8, "utf-8-sig"),
    (codecs.BOM_UTF16_LE, "utf-16"),
    (codecs.BOM_UTF16_BE, "utf-16"),
)


class RejectedDocumentError(DocumentError):
    def __init__(self, reason: SkipReason, detail: str = "") -> None:
        super().__init__(detail or reason.label)
        self.reason = reason
        self.detail = detail


def load_document(raw: bytes, *, max_depth: int) -> Mapping[str, object]:
    text = _decode(raw)
    try:
        document = json.loads(text, parse_constant=_refuse_constant)
    except RecursionError:
        raise RejectedDocumentError(SkipReason.TOO_DEEP) from None
    except ValueError as error:
        raise RejectedDocumentError(SkipReason.INVALID_JSON, _short(error)) from None
    if not isinstance(document, dict):
        raise RejectedDocumentError(SkipReason.NOT_OBJECT)
    if nesting_depth(document, max_depth) > max_depth:
        raise RejectedDocumentError(SkipReason.TOO_DEEP, f"mais de {max_depth} níveis")
    return document


def nesting_depth(document: object, limit: int) -> int:
    deepest = 0
    pending: list[tuple[object, int]] = [(document, 1)]
    while pending:
        value, depth = pending.pop()
        if not isinstance(value, dict | list):
            continue
        deepest = max(deepest, depth)
        if deepest > limit:
            return deepest
        children = value.values() if isinstance(value, dict) else value
        pending.extend((child, depth + 1) for child in children)
    return deepest


def _decode(raw: bytes) -> str:
    encoding = next((name for bom, name in ENCODINGS_BY_BOM if raw.startswith(bom)), "utf-8")
    try:
        return raw.decode(encoding)
    except UnicodeDecodeError:
        raise RejectedDocumentError(SkipReason.INVALID_JSON, "texto que não é UTF-8 nem UTF-16 com BOM") from None


def _refuse_constant(name: str) -> object:
    raise ValueError(f"constante não permitida em JSON: {name}")


def _short(error: ValueError) -> str:
    return str(error).splitlines()[0][:160] if str(error) else "JSON inválido"

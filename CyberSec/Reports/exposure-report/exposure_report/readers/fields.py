from __future__ import annotations

from collections.abc import Mapping

from exposure_report.domain.text import shorten

MAX_ITEMS = 2_000
MAX_TEXT = 600
EMPTY: Mapping[str, object] = {}


def mapping(value: object) -> Mapping[str, object]:
    return value if isinstance(value, dict) else EMPTY


def child(document: Mapping[str, object], *keys: str) -> Mapping[str, object]:
    current = document
    for key in keys:
        current = mapping(current.get(key))
    return current


def items(value: object, limit: int = MAX_ITEMS) -> tuple[object, ...]:
    return tuple(value[:limit]) if isinstance(value, list) else ()


def mappings(value: object, limit: int = MAX_ITEMS) -> tuple[Mapping[str, object], ...]:
    return tuple(entry for entry in items(value, limit) if isinstance(entry, dict))


def text(value: object, max_length: int = MAX_TEXT) -> str:
    if isinstance(value, str):
        return shorten(value.strip(), max_length)
    if isinstance(value, bool) or value is None:
        return ""
    if isinstance(value, int | float):
        return str(value)
    return ""


def texts(value: object, limit: int = MAX_ITEMS, max_length: int = MAX_TEXT) -> tuple[str, ...]:
    return tuple(found for found in (text(entry, max_length) for entry in items(value, limit)) if found)


def integer(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def flag(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def joined(values: tuple[str, ...] | list[str], separator: str = "; ") -> str:
    return separator.join(value for value in values if value)

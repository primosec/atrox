from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from asn_explorer.domain.text import printable

MAX_TEXT_LENGTH = 256
DEFAULT_MAX_ITEMS = 50


@dataclass(frozen=True, slots=True)
class JsonDocument:
    url: str
    payload: object


class JsonFetcher(Protocol):
    def fetch_json(self, url: str, *, timeout: float, max_bytes: int, accept: str = ...) -> JsonDocument: ...


def as_mapping(value: object) -> Mapping[str, object]:
    if isinstance(value, dict):
        return {str(key): item for key, item in value.items()}
    return {}


def as_list(value: object, limit: int = DEFAULT_MAX_ITEMS) -> list[object]:
    if isinstance(value, list):
        return value[:limit]
    return []


def as_text(value: object, max_length: int = MAX_TEXT_LENGTH) -> str:
    if isinstance(value, str):
        return printable(value.strip(), max_length)
    return ""


def as_int(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None

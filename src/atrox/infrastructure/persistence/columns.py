from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from pathlib import Path, PurePath

from atrox.domain.errors import DomainValidationError
from atrox.domain.value_objects import ContentHash

MAX_PAGE_SIZE = 1_000


def encode_datetime(value: datetime) -> str:
    if value.tzinfo is None:
        raise DomainValidationError("Datas persistidas precisam informar o fuso horário")
    return value.astimezone(UTC).isoformat()


def encode_optional_datetime(value: datetime | None) -> str | None:
    return None if value is None else encode_datetime(value)


def decode_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


def decode_optional_datetime(value: str | None) -> datetime | None:
    return None if value is None else decode_datetime(value)


def encode_bool(value: bool) -> int:
    return 1 if value else 0


def decode_bool(value: int) -> bool:
    return bool(value)


def encode_optional_path(value: PurePath | None) -> str | None:
    return None if value is None else str(value)


def decode_optional_path(value: str | None) -> Path | None:
    return None if value is None else Path(value)


def decode_optional_pure_path(value: str | None) -> PurePath | None:
    return None if value is None else PurePath(value)


def encode_optional_hash(value: ContentHash | None) -> str | None:
    return None if value is None else str(value)


def decode_optional_hash(value: str | None) -> ContentHash | None:
    return None if value is None else ContentHash.parse(value)


def encode_text_set(values: Iterable[str]) -> str:
    return json.dumps(sorted(values))


def decode_text_set(value: str) -> frozenset[str]:
    return frozenset(str(item) for item in json.loads(value))


def encode_text_mapping(values: Mapping[str, str]) -> str:
    return json.dumps(dict(values), ensure_ascii=False, sort_keys=True)


def decode_text_mapping(value: str) -> dict[str, str]:
    return {str(key): str(item) for key, item in json.loads(value).items()}


def clamp_page_size(limit: int) -> int:
    return max(0, min(limit, MAX_PAGE_SIZE))


def clamp_offset(offset: int) -> int:
    return max(0, offset)

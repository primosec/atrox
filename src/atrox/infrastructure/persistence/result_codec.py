from __future__ import annotations

import json
from collections.abc import Iterable

from atrox.domain.entities import ResultField


def encode_result_fields(fields: Iterable[ResultField]) -> str:
    return json.dumps([[field.name, field.value] for field in fields], ensure_ascii=False, separators=(",", ":"))


def decode_result_fields(value: str) -> tuple[ResultField, ...]:
    return tuple(ResultField(str(name), str(content)) for name, content in json.loads(value))

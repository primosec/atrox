from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from atrox.domain.entities import ParameterKind, ToolParameter


def encode_parameters(parameters: Iterable[ToolParameter]) -> str:
    return json.dumps([_encode(parameter) for parameter in parameters], ensure_ascii=False, separators=(",", ":"))


def decode_parameters(value: str) -> tuple[ToolParameter, ...]:
    return tuple(_decode(item) for item in json.loads(value))


def _encode(parameter: ToolParameter) -> dict[str, Any]:
    return {
        "name": parameter.name,
        "kind": parameter.kind.value,
        "label": parameter.label,
        "flag": parameter.flag,
        "required": parameter.required,
        "default": parameter.default,
        "choices": list(parameter.choices),
        "minimum": parameter.minimum,
        "maximum": parameter.maximum,
        "description": parameter.description,
    }


def _decode(item: dict[str, Any]) -> ToolParameter:
    return ToolParameter(
        name=str(item["name"]),
        kind=ParameterKind(item["kind"]),
        label=str(item["label"]),
        flag=str(item["flag"]),
        required=bool(item["required"]),
        default=None if item["default"] is None else str(item["default"]),
        choices=tuple(str(choice) for choice in item["choices"]),
        minimum=None if item["minimum"] is None else int(item["minimum"]),
        maximum=None if item["maximum"] is None else int(item["maximum"]),
        description=str(item["description"]),
    )

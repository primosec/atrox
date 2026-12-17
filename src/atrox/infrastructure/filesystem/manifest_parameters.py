from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from atrox.domain.entities import ParameterKind, ToolParameter, ensure_parameter_set
from atrox.domain.entities.parameter import FALSE_VALUE, MAX_PARAMETERS, TRUE_VALUE
from atrox.domain.errors import DomainValidationError

MAX_LABEL_LENGTH = 40
PARAMETER_KEYS = frozenset(
    {"name", "label", "type", "flag", "required", "default", "choices", "minimum", "maximum", "description"}
)
IGNORED_PREFIX = "Parâmetros do manifesto ignorados"


def parse_parameters(raw: object) -> tuple[tuple[ToolParameter, ...], tuple[str, ...]]:
    if raw is None:
        return (), ()
    if not isinstance(raw, list):
        return (), (f"{IGNORED_PREFIX}: declare cada parâmetro com [[parameters]]",)
    if len(raw) > MAX_PARAMETERS:
        return (), (f"{IGNORED_PREFIX}: limite de {MAX_PARAMETERS} parâmetros excedido",)
    warnings: list[str] = []
    try:
        parameters = ensure_parameter_set(
            _parameter(position, item, warnings) for position, item in enumerate(raw, start=1)
        )
    except DomainValidationError as error:
        return (), (*warnings, f"{IGNORED_PREFIX}: {error}")
    return parameters, tuple(warnings)


def printable_label(raw: str) -> str:
    printable = "".join(character if character.isprintable() else "?" for character in raw)
    if len(printable) > MAX_LABEL_LENGTH:
        return printable[: MAX_LABEL_LENGTH - 3] + "..."
    return printable


def _parameter(position: int, item: object, warnings: list[str]) -> ToolParameter:
    if not isinstance(item, dict):
        raise DomainValidationError(f"o parâmetro {position} não é uma tabela")
    warnings.extend(
        f"Campo parameters.{printable_label(key)} desconhecido no parâmetro {position}; ignorado"
        for key in sorted(set(item) - PARAMETER_KEYS)
    )
    kind_text = _text(item, "type", position)
    try:
        kind = ParameterKind(kind_text)
    except ValueError:
        message = f"tipo {printable_label(kind_text)!r} desconhecido no parâmetro {position}"
        raise DomainValidationError(message) from None
    return ToolParameter(
        name=_text(item, "name", position),
        kind=kind,
        label=_text(item, "label", position),
        flag=_text(item, "flag", position),
        required=_flag(item, "required", position),
        default=_default(item, position),
        choices=_choices(item, position),
        minimum=_integer(item, "minimum", position),
        maximum=_integer(item, "maximum", position),
        description=_text(item, "description", position),
    )


def _text(item: Mapping[str, Any], key: str, position: int) -> str:
    value = item.get(key, "")
    if not isinstance(value, str):
        raise DomainValidationError(f"{key} precisa ser texto no parâmetro {position}")
    return value.strip()


def _flag(item: Mapping[str, Any], key: str, position: int) -> bool:
    value = item.get(key, False)
    if not isinstance(value, bool):
        raise DomainValidationError(f"{key} precisa ser true ou false no parâmetro {position}")
    return value


def _integer(item: Mapping[str, Any], key: str, position: int) -> int | None:
    value = item.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise DomainValidationError(f"{key} precisa ser inteiro no parâmetro {position}")
    return value


def _choices(item: Mapping[str, Any], position: int) -> tuple[str, ...]:
    value = item.get("choices", [])
    if not isinstance(value, list) or not all(isinstance(choice, str) for choice in value):
        raise DomainValidationError(f"choices precisa ser uma lista de textos no parâmetro {position}")
    return tuple(value)


def _default(item: Mapping[str, Any], position: int) -> str | None:
    value = item.get("default")
    if value is None or isinstance(value, str):
        return value
    if isinstance(value, bool):
        return TRUE_VALUE if value else FALSE_VALUE
    if isinstance(value, int):
        return str(value)
    raise DomainValidationError(f"default precisa ser texto, inteiro ou booleano no parâmetro {position}")

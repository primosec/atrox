from __future__ import annotations

import re
from collections.abc import Mapping

TomlValue = str | int | bool

_BARE_KEY = re.compile(r"^[A-Za-z0-9_-]+$")
_SIMPLE_ESCAPES: dict[str, str] = {
    "\\": "\\\\",
    '"': '\\"',
    "\b": "\\b",
    "\t": "\\t",
    "\n": "\\n",
    "\f": "\\f",
    "\r": "\\r",
}


def render_toml(table: Mapping[str, TomlValue]) -> str:
    return "".join(f"{_render_key(key)} = {render_value(value)}\n" for key, value in table.items())


def render_value(value: TomlValue) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    return f'"{escape_string(value)}"'


def escape_string(value: str) -> str:
    return "".join(_escape_character(character) for character in value)


def _escape_character(character: str) -> str:
    if character in _SIMPLE_ESCAPES:
        return _SIMPLE_ESCAPES[character]
    code_point = ord(character)
    if code_point < 0x20 or code_point == 0x7F:
        return f"\\u{code_point:04X}"
    return character


def _render_key(key: str) -> str:
    if not _BARE_KEY.match(key):
        raise ValueError(f"Chave TOML inválida: {key!r}")
    return key

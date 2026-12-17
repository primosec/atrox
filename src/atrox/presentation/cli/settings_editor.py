from __future__ import annotations

from collections.abc import Iterator
from dataclasses import fields, replace
from typing import Any

from atrox.application.settings import AppSettings
from atrox.domain.errors import ConfigurationError

TRUE_VALUES = frozenset({"true", "sim", "yes", "on", "1"})
FALSE_VALUES = frozenset({"false", "nao", "não", "no", "off", "0"})
LIST_SEPARATOR = ","


def setting_items(settings: AppSettings) -> Iterator[tuple[str, Any]]:
    for section_field in fields(settings):
        section = getattr(settings, section_field.name)
        for value_field in fields(section):
            yield f"{section_field.name}.{value_field.name}", getattr(section, value_field.name)


def format_setting(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, tuple):
        return f"{LIST_SEPARATOR} ".join(str(item) for item in value)
    return str(value)


def apply_setting(settings: AppSettings, dotted_key: str, raw_value: str) -> AppSettings:
    section_name, key = _split_key(dotted_key)
    section = _section(settings, section_name)
    if key not in {value_field.name for value_field in fields(section)}:
        raise ConfigurationError(f"Chave de configuração desconhecida: {dotted_key}")
    value = parse_value(dotted_key, raw_value, getattr(section, key))
    return replace(settings, **{section_name: replace(section, **{key: value})})


def parse_value(dotted_key: str, raw_value: str, current: object) -> object:
    text = raw_value.strip()
    if isinstance(current, bool):
        return _parse_bool(dotted_key, text)
    if isinstance(current, int):
        return _parse_int(dotted_key, text)
    if isinstance(current, tuple):
        return tuple(item.strip() for item in text.split(LIST_SEPARATOR) if item.strip())
    if isinstance(current, str):
        return text
    raise ConfigurationError(f"Tipo de valor não suportado para {dotted_key}")


def _split_key(dotted_key: str) -> tuple[str, str]:
    section_name, separator, key = dotted_key.strip().partition(".")
    if not separator or not section_name or not key:
        raise ConfigurationError("Informe a chave no formato seção.chave, por exemplo security.idle_lock_minutes")
    return section_name, key


def _section(settings: AppSettings, section_name: str) -> Any:
    if section_name not in {section_field.name for section_field in fields(settings)}:
        raise ConfigurationError(f"Seção de configuração desconhecida: {section_name}")
    return getattr(settings, section_name)


def _parse_bool(dotted_key: str, text: str) -> bool:
    normalized = text.lower()
    if normalized in TRUE_VALUES:
        return True
    if normalized in FALSE_VALUES:
        return False
    raise ConfigurationError(f"Valor inválido para {dotted_key}: use true ou false")


def _parse_int(dotted_key: str, text: str) -> int:
    try:
        return int(text)
    except ValueError:
        raise ConfigurationError(f"Valor inválido para {dotted_key}: informe um número inteiro") from None

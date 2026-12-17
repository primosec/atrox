from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import fields
from typing import Any, Literal, get_args, get_origin, get_type_hints

from atrox.application.settings import AppSettings
from atrox.domain.errors import ConfigurationError

Coercer = Callable[[object, str], object]


def settings_from_document(document: Mapping[str, object]) -> AppSettings:
    section_types = get_type_hints(AppSettings)
    sections: dict[str, Any] = {
        section.name: _build_section(section_types[section.name], document[section.name], section.name)
        for section in fields(AppSettings)
        if section.name in document
    }
    return AppSettings(**sections)


def settings_to_document(settings: AppSettings) -> dict[str, dict[str, object]]:
    return {section.name: _section_to_table(getattr(settings, section.name)) for section in fields(AppSettings)}


def _build_section(section_type: type[Any], raw: object, section_name: str) -> object:
    if not isinstance(raw, dict):
        raise ConfigurationError(f"A seção [{section_name}] do arquivo de configuração deve ser uma tabela")
    hints = get_type_hints(section_type)
    values = {
        option.name: _coerce(hints[option.name], raw[option.name], f"{section_name}.{option.name}")
        for option in fields(section_type)
        if option.name in raw
    }
    try:
        return section_type(**values)
    except ConfigurationError as error:
        raise ConfigurationError(f"Configuração inválida em [{section_name}]: {error}") from error


def _section_to_table(section: Any) -> dict[str, object]:
    return {option.name: _to_toml_value(getattr(section, option.name)) for option in fields(section)}


def _to_toml_value(value: object) -> object:
    if isinstance(value, tuple):
        return list(value)
    return value


def _coerce(expected: object, value: object, key: str) -> object:
    origin = get_origin(expected)
    if origin is Literal:
        return _coerce_literal(get_args(expected), value, key)
    if origin is tuple:
        return _coerce_text_tuple(value, key)
    coercer = _SCALAR_COERCERS.get(expected)
    if coercer is None:
        raise ConfigurationError(f"Tipo de configuração não suportado para '{key}'")
    return coercer(value, key)


def _invalid(key: str, expectation: str) -> ConfigurationError:
    return ConfigurationError(f"Valor inválido para '{key}': esperado {expectation}")


def _coerce_bool(value: object, key: str) -> bool:
    if not isinstance(value, bool):
        raise _invalid(key, "verdadeiro ou falso (true/false)")
    return value


def _coerce_int(value: object, key: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise _invalid(key, "número inteiro")
    return value


def _coerce_text(value: object, key: str) -> str:
    if not isinstance(value, str):
        raise _invalid(key, "texto")
    return value


def _coerce_literal(options: tuple[object, ...], value: object, key: str) -> object:
    if value not in options:
        raise _invalid(key, "um dos valores " + ", ".join(str(option) for option in options))
    return value


def _coerce_text_tuple(value: object, key: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise _invalid(key, "lista de textos")
    return tuple(value)


_SCALAR_COERCERS: dict[object, Coercer] = {
    bool: _coerce_bool,
    int: _coerce_int,
    str: _coerce_text,
}

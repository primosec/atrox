from __future__ import annotations

import tomllib

import pytest

from installer.toml_writer import escape_string, render_toml, render_value

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "value",
    [
        "simples",
        "acentuação e cedilha",
        'aspas "duplas" e \\barras\\',
        "C:\\Users\\analista\\atrox\\.venv",
        "quebra\nde\tlinha\r",
        "controle\x00\x1f\x7f",
        "",
    ],
)
def test_strings_round_trip_through_tomllib(value: str) -> None:
    document = render_toml({"campo": value})

    assert tomllib.loads(document) == {"campo": value}


def test_booleans_and_integers_are_rendered_natively() -> None:
    document = render_toml({"ativo": True, "inativo": False, "versao": 1})

    assert tomllib.loads(document) == {"ativo": True, "inativo": False, "versao": 1}


def test_boolean_is_not_rendered_as_integer() -> None:
    assert render_value(True) == "true"


def test_control_characters_use_unicode_escapes() -> None:
    assert escape_string("\x01") == "\\u0001"


@pytest.mark.parametrize("key", ["com espaço", "", "ponto.separado", 'aspas"'])
def test_invalid_keys_are_rejected(key: str) -> None:
    with pytest.raises(ValueError, match="Chave TOML inválida"):
        render_toml({key: "valor"})

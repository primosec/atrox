from __future__ import annotations

import pytest

from asn_explorer.domain.asn import asdot, format_asn, special_range
from asn_explorer.domain.errors import InvalidTargetError
from asn_explorer.domain.target import TargetKind, parse_target


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("AS13335", 13335),
        ("as13335", 13335),
        ("ASN13335", 13335),
        ("13335", 13335),
        ("  AS3333  ", 3333),
        ("AS3.4", 3 * 65_536 + 4),
        ("4294967294", None),
    ],
)
def test_asn_forms_are_accepted(raw: str, expected: int | None) -> None:
    if expected is None:
        with pytest.raises(InvalidTargetError, match="uso privado"):
            parse_target(raw)
        return

    target = parse_target(raw)

    assert target.kind is TargetKind.ASN
    assert target.asn == expected
    assert target.label == f"AS{expected}"


@pytest.mark.parametrize(
    ("number", "reason"),
    [
        (0, "RFC 7607"),
        (23_456, "RFC 6793"),
        (64_496, "RFC 5398"),
        (64_511, "RFC 5398"),
        (64_512, "RFC 6996"),
        (65_534, "RFC 6996"),
        (65_535, "RFC 7300"),
        (65_536, "RFC 5398"),
        (65_551, "RFC 5398"),
        (65_552, "IANA"),
        (131_071, "IANA"),
        (4_200_000_000, "RFC 6996"),
        (4_294_967_295, "RFC 7300"),
    ],
)
def test_special_purpose_asns_are_refused_with_reference(number: int, reason: str) -> None:
    with pytest.raises(InvalidTargetError, match=reason):
        parse_target(f"AS{number}")


@pytest.mark.parametrize("number", [1, 23_455, 23_457, 64_495, 131_072, 4_199_999_999])
def test_boundaries_of_special_ranges_are_public(number: int) -> None:
    assert special_range(number) is None
    assert parse_target(str(number)).asn == number


def test_asn_beyond_32_bits_is_refused() -> None:
    with pytest.raises(InvalidTargetError, match="fora da faixa de 32 bits"):
        parse_target("AS99999999999")


def test_asdot_part_above_limit_is_refused() -> None:
    with pytest.raises(InvalidTargetError, match="asdot"):
        parse_target("AS70000.1")


@pytest.mark.parametrize(("raw", "expected"), [("1.1.1.1", "1.1.1.1"), ("2606:4700::1111", "2606:4700::1111")])
def test_public_addresses_are_accepted(raw: str, expected: str) -> None:
    target = parse_target(raw)

    assert target.kind is TargetKind.IP
    assert target.asn is None
    assert target.address == expected
    assert target.label == expected


def test_bracketed_ipv6_is_normalized() -> None:
    assert parse_target("[2606:4700:0:0::1111]").address == "2606:4700::1111"


@pytest.mark.parametrize("raw", ["10.0.0.1", "127.0.0.1", "192.168.1.1", "169.254.0.1", "::1", "fe80::1", "fc00::1"])
def test_non_global_addresses_are_refused(raw: str) -> None:
    with pytest.raises(InvalidTargetError, match="não é roteável publicamente"):
        parse_target(raw)


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ("", "Informe o alvo"),
        ("   ", "Informe o alvo"),
        ("1.1.1.0/24", "não um prefixo"),
        ("example.com", "Domínios não são aceitos"),
        ("AS 13335", "Alvo inválido"),
        ("AS13\n335", "Alvo inválido"),
        ("AS13335\x1b[31m", "Alvo inválido"),
        ("A" * 65, "Alvo inválido"),
        ("ASX", "não reconhecido"),
        ("-13335", "não reconhecido"),
    ],
)
def test_invalid_targets_are_explained(raw: str, message: str) -> None:
    with pytest.raises(InvalidTargetError, match=message):
        parse_target(raw)


def test_control_characters_are_escaped_in_messages() -> None:
    with pytest.raises(InvalidTargetError) as caught:
        parse_target("AS1\x1b[2J")

    assert "\x1b" not in str(caught.value)
    assert "\\x1b" in str(caught.value)


def test_asdot_and_format_helpers() -> None:
    assert format_asn(13335) == "AS13335"
    assert asdot(13335) == "13335"
    assert asdot(65_546) == "1.10"

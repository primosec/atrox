from __future__ import annotations

import pytest

from atrox_recon.domain.errors import InvalidTargetError
from atrox_recon.domain.target import (
    TargetKind,
    domain_to_unicode,
    estimate_registrable_domain,
    is_within_domain,
    normalize_domain,
    parse_target,
)
from atrox_recon.domain.text import printable
from atrox_recon.modules.subdomain_names import split_candidates


@pytest.mark.parametrize(
    ("raw", "kind", "value"),
    [
        ("example.com", TargetKind.DOMAIN, "example.com"),
        ("  Example.COM.  ", TargetKind.DOMAIN, "example.com"),
        ("https://www.example.com/caminho?x=1", TargetKind.DOMAIN, "www.example.com"),
        ("http://example.com:80/", TargetKind.DOMAIN, "example.com"),
        ("192.0.2.10", TargetKind.IPV4, "192.0.2.10"),
        ("2001:DB8::1", TargetKind.IPV6, "2001:db8::1"),
        ("https://[2001:db8::1]/", TargetKind.IPV6, "2001:db8::1"),
        ("exämple.com", TargetKind.DOMAIN, "xn--exmple-cua.com"),
    ],
)
def test_parse_target_normalizes_input(raw: str, kind: TargetKind, value: str) -> None:
    target = parse_target(raw)

    assert target.kind is kind
    assert target.value == value


def test_unicode_display_is_preserved_for_idn() -> None:
    target = parse_target("exämple.com")

    assert target.display == "exämple.com"
    assert domain_to_unicode(target.value) == "exämple.com"


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "localhost",
        "exa mple.com",
        "example.com/path",
        "user@example.com",
        "*.example.com",
        "-example.com",
        "example-.com",
        "a..com",
        "example.123",
        "example.com:8443",
        "ftp://example.com",
        "https://user:senha@example.com/",
        "https://example.com:8443/",
        "http://[",
        "https://a]b/",
        "example\x00.com",
        "a" * 64 + ".com",
        ".".join(["a" * 60] * 5) + ".com",
    ],
)
def test_parse_target_rejects_invalid_values(raw: str) -> None:
    with pytest.raises(InvalidTargetError):
        parse_target(raw)


def test_invalid_target_message_escapes_control_characters() -> None:
    with pytest.raises(InvalidTargetError) as error:
        normalize_domain("exa\tmple")

    assert "\t" not in str(error.value)


@pytest.mark.parametrize(
    ("domain", "registrable"),
    [
        ("example.com", "example.com"),
        ("www.example.com", "example.com"),
        ("a.b.example.com.br", "example.com.br"),
        ("example.com.br", "example.com.br"),
        ("shop.example.co.uk", "example.co.uk"),
    ],
)
def test_registrable_domain_estimate(domain: str, registrable: str) -> None:
    assert estimate_registrable_domain(domain) == registrable


def test_is_within_domain_requires_label_boundary() -> None:
    assert is_within_domain("api.example.com", "example.com")
    assert is_within_domain("example.com", "example.com")
    assert not is_within_domain("badexample.com", "example.com")


def test_printable_escapes_and_truncates() -> None:
    assert printable("a\x1b[31mb") == "a\\x1b[31mb"
    assert printable("x" * 20, 10) == "xxxxxxx..."


def test_split_candidates_filters_and_deduplicates() -> None:
    split = split_candidates(
        "example.com",
        ["*.api.example.com", "API.example.com", "example.com", "evil.com", "bad_name.example.com", ""],
    )

    assert split.valid == ("api.example.com",)
    assert split.discarded == ("evil.com", "bad_name.example.com")

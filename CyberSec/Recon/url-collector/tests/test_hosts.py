from __future__ import annotations

import pytest

from url_collector.domain.errors import InvalidInputError
from url_collector.domain.hosts import DomainScope, ascii_host, is_ip_literal, parse_domain


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("example.com", "example.com"),
        ("  EXAMPLE.com. ", "example.com"),
        ("München.de", "xn--mnchen-3ya.de"),
        ("sub.example.co.uk", "sub.example.co.uk"),
        ("xn--mnchen-3ya.de", "xn--mnchen-3ya.de"),
    ],
)
def test_valid_domains_are_normalized(text: str, expected: str) -> None:
    assert parse_domain(text) == expected


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("https://example.com", "sem esquema"),
        ("example.com/admin", "sem esquema"),
        ("localhost", "example.com"),
        ("", "inválido"),
        ("192.0.2.10", "inválido"),
        ("exa_mple.com", "example.com"),
        ("-example.com", "example.com"),
        ("example..com", "inválido"),
        ("a" * 64 + ".com", "inválido"),
        ("example.123", "numérico"),
        ("exemplo\x1b[31m.com", "\\x1b"),
    ],
)
def test_invalid_domains_are_refused(text: str, message: str) -> None:
    with pytest.raises(InvalidInputError, match=message.replace("\\", "\\\\").replace("[", "\\[")):
        parse_domain(text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Example.COM", "example.com"),
        ("_dmarc.example.com", "_dmarc.example.com"),
        ("münchen.example.com", "xn--mnchen-3ya.example.com"),
        ("2001:DB8::1", "[2001:db8::1]"),
        ("192.0.2.1", "192.0.2.1"),
        ("bad host", None),
        ("", None),
        ("a%20b.com", None),
        ("::zz", None),
    ],
)
def test_url_hosts(text: str, expected: str | None) -> None:
    assert ascii_host(text) == expected


def test_ip_literals() -> None:
    assert is_ip_literal("[2001:db8::1]")
    assert is_ip_literal("10.0.0.1")
    assert not is_ip_literal("example.com")


def test_scope_with_and_without_subdomains() -> None:
    exact = DomainScope("example.com")
    wide = DomainScope("example.com", include_subdomains=True)

    assert exact.contains("example.com")
    assert not exact.contains("www.example.com")
    assert wide.contains("a.b.example.com")
    assert not wide.contains("notexample.com")
    assert not wide.contains("example.com.evil.test")
    assert exact.label == "somente example.com"
    assert wide.label == "example.com e subdomínios"

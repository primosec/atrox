from __future__ import annotations

import pytest

from tech_fingerprint.domain.errors import InvalidTargetError
from tech_fingerprint.domain.target import WebTarget, parse_target


@pytest.mark.parametrize(
    ("raw", "url"),
    [
        ("example.com", "https://example.com/"),
        ("  Example.COM.  ", "https://example.com/"),
        ("http://example.com", "http://example.com/"),
        ("https://www.example.com:8443/app?x=1#frag", "https://www.example.com:8443/app?x=1"),
        ("http://localhost:3000/", "http://localhost:3000/"),
        ("http://192.0.2.10/", "http://192.0.2.10/"),
        ("https://[2001:db8::1]:8443/", "https://[2001:db8::1]:8443/"),
        ("açaí.com.br", "https://xn--aa-4iaz.com.br/"),
        ("https://example.com:443/", "https://example.com/"),
    ],
)
def test_valid_targets_are_normalized(raw: str, url: str) -> None:
    assert parse_target(raw).url == url


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ("", "Informe o alvo"),
        ("ftp://example.com/", "Somente URLs http:// e https://"),
        ("https://user:pass@example.com/", "usuário ou senha"),
        ("https://example.com:99999/", "Porta inválida"),
        ("https://exa mple.com/", "espaços"),
        ("https://-bad-.com/", "Nome de host inválido"),
        ("https://" + "a" * 64 + ".com/", "Nome de host inválido"),
        ("https:///path", "URL sem host"),
        ("http://[", "URL inválida"),
        ("http://a]b/", "URL inválida"),
        ("x" * 2_049, "acima de 2048"),
    ],
)
def test_invalid_targets_are_rejected(raw: str, message: str) -> None:
    with pytest.raises(InvalidTargetError, match=message):
        parse_target(raw)


def test_same_site_ignores_www_prefix_and_scheme() -> None:
    target = parse_target("http://example.com/")

    assert target.same_site(parse_target("https://www.example.com/login"))
    assert not target.same_site(parse_target("https://example.org/"))
    assert not target.same_site(parse_target("https://evil-example.com/"))
    assert not target.same_site(parse_target("https://example.com.evil.net/"))


def test_authority_hides_default_port_only() -> None:
    assert WebTarget("https", "example.com", 443).authority == "example.com"
    assert WebTarget("http", "example.com", 443).authority == "example.com:443"
    assert WebTarget("https", "2001:db8::1", 443).authority == "[2001:db8::1]"

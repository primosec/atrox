from __future__ import annotations

import pytest

from url_collector.domain.sensitivity import MASK, is_sensitive_name, looks_like_secret
from url_collector.domain.urls import MAX_URL_LENGTH, CollectedUrl, QueryParameter, Rejection, normalize_url


def _normalized(text: str) -> CollectedUrl:
    outcome = normalize_url(text)
    assert isinstance(outcome, CollectedUrl)
    return outcome


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("HTTPS://Example.COM", "https://example.com/"),
        ("https://example.com:443/a#frag", "https://example.com/a"),
        ("http://example.com:80/a", "http://example.com/a"),
        ("https://example.com:8443/a", "https://example.com:8443/a"),
        ("http://example.com:443/a", "http://example.com:443/a"),
        ("https://example.com?x=1", "https://example.com/?x=1"),
        ("https://example.com/?", "https://example.com/"),
        ("https://example.com/a b", "https://example.com/a%20b"),
        ("https://example.com/ação", "https://example.com/a%C3%A7%C3%A3o"),
        ("https://example.com/a%20b", "https://example.com/a%20b"),
        ("https://münchen.de/", "https://xn--mnchen-3ya.de/"),
        ("https://[2001:DB8::1]:443/x", "https://[2001:db8::1]/x"),
        ("https://example.com./x", "https://example.com/x"),
        ("https://example.com/<script>", "https://example.com/%3Cscript%3E"),
        ("https://example.com/a\x1b[31m", "https://example.com/a%1B%5B31m"),
    ],
)
def test_normalization(text: str, expected: str) -> None:
    assert _normalized(text).url == expected


@pytest.mark.parametrize(
    ("text", "rejection"),
    [
        ("ftp://example.com/x", Rejection.SCHEME),
        ("file:///etc/passwd", Rejection.SCHEME),
        ("example.com/x", Rejection.INVALID),
        ("https://", Rejection.INVALID),
        ("https://exa mple.com/", Rejection.INVALID),
        ("https://example.com:99999/", Rejection.INVALID),
        ("https://[::zz]/", Rejection.INVALID),
        ("https://example.com/" + "a" * MAX_URL_LENGTH, Rejection.TOO_LONG),
        ("https://example.com/" + "ç" * 700, Rejection.TOO_LONG),
    ],
)
def test_rejections(text: str, rejection: Rejection) -> None:
    assert normalize_url(text) is rejection


def test_credentials_are_removed() -> None:
    item = _normalized("https://admin:SenhaForte@example.com/painel")

    assert item.url == "https://example.com/painel"
    assert item.had_credentials
    assert "SenhaForte" not in repr(item)


def test_sensitive_values_are_masked_and_names_kept() -> None:
    item = _normalized("https://example.com/a?id=7&api_key=SEGREDO&Senha=123&sessionId=&next=/home")

    assert item.url == f"https://example.com/a?id=7&api_key={MASK}&Senha={MASK}&sessionId=&next=/home"
    assert "SEGREDO" not in repr(item)
    assert item.parameters == (
        QueryParameter("id"),
        QueryParameter("api_key", sensitive=True),
        QueryParameter("Senha", sensitive=True),
        QueryParameter("sessionId", sensitive=True),
        QueryParameter("next"),
    )
    assert item.masked


def test_secret_looking_values_are_masked_even_with_innocent_names() -> None:
    jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.c2lnbmF0dXJh"
    item = _normalized(f"https://example.com/?q={jwt}&ref=AKIAABCDEFGHIJKLMNOP")

    assert jwt not in item.url
    assert "AKIA" not in item.url
    assert all(parameter.sensitive for parameter in item.parameters)


def test_parameter_names_are_decoded_and_escaped() -> None:
    item = _normalized("https://example.com/?user%5Bname%5D=a&%0Abad=1&&=x")

    assert [parameter.name for parameter in item.parameters] == ["user[name]", "\\x0abad"]
    assert "\n" not in item.url


def test_repeated_parameter_keeps_sensitivity() -> None:
    item = _normalized("https://example.com/?q=eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.x&q=1")

    assert item.parameters == (QueryParameter("q", sensitive=True),)


@pytest.mark.parametrize(
    "name",
    [
        "token",
        "access_token",
        "apiKey",
        "api-key",
        "X-Amz-Signature",
        "client_secret",
        "password",
        "senha",
        "PHPSESSID",
        "jsessionid",
        "auth",
        "key",
        "userPass",
        "csrf_token",
        "code",
        "chave",
    ],
)
def test_sensitive_names(name: str) -> None:
    assert is_sensitive_name(name)


@pytest.mark.parametrize("name", ["id", "q", "page", "keyword", "author", "monkey", "lang", "next", "sort"])
def test_ordinary_names(name: str) -> None:
    assert not is_sensitive_name(name)


def test_secret_value_patterns() -> None:
    assert looks_like_secret("ghp_" + "a" * 36)
    assert looks_like_secret("xoxb-1234567890-abc")
    assert not looks_like_secret("hello-world")

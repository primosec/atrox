from __future__ import annotations

import ssl

import pytest

from tech_fingerprint import USER_AGENT
from tech_fingerprint.application.options import FingerprintOptions
from tech_fingerprint.domain.errors import NetworkError, RequestTimeoutError, TlsVerificationError
from tech_fingerprint.domain.target import parse_target
from tech_fingerprint.infrastructure.http_fetcher import (
    HttpPageFetcher,
    detect_charset,
    read_up_to,
    redirect_target,
    tls_context,
)
from tests.fakes import FakeResponse, FakeServer, SteppingMonotonic

OPTIONS = FingerprintOptions(timeout=5, max_bytes=16 * 1_024, max_redirects=3)


def _redirect(location: str, status: int = 301) -> FakeResponse:
    return FakeResponse(status, headers=[("Location", location)], reason="Moved")


def _fetcher(server: FakeServer, step: float = 0.0) -> HttpPageFetcher:
    return HttpPageFetcher(server.connect, SteppingMonotonic(step))


def test_simple_page_is_fetched_with_safe_headers() -> None:
    server = FakeServer(
        {
            "https://example.com/": FakeResponse(
                body=b"<html>ok</html>", headers=[("Server", "nginx"), ("Content-Type", "text/html")]
            )
        }
    )

    page = _fetcher(server).fetch(parse_target("example.com"), OPTIONS)

    method, url, headers, verify = server.requests[0]
    assert (method, url, verify) == ("GET", "https://example.com/", True)
    assert headers["User-Agent"] == USER_AGENT
    assert headers["Accept-Encoding"] == "identity"
    assert page.body == "<html>ok</html>"
    assert page.header("server") == "nginx"
    assert page.tls_verified is True
    assert server.closed == 1


def test_user_agent_is_plain_ascii() -> None:
    assert USER_AGENT.isascii()
    assert USER_AGENT.isprintable()


def test_redirects_inside_the_site_are_followed() -> None:
    server = FakeServer(
        {
            "http://example.com/": _redirect("https://example.com/"),
            "https://example.com/": _redirect("/home", 302),
            "https://example.com/home": FakeResponse(body=b"home"),
        }
    )

    page = _fetcher(server).fetch(parse_target("http://example.com/"), OPTIONS)

    assert page.final_url == "https://example.com/home"
    assert [redirect.location for redirect in page.redirects] == ["https://example.com/", "https://example.com/home"]
    assert page.notes == ()


def test_downgrade_from_https_to_http_is_reported() -> None:
    server = FakeServer(
        {
            "https://example.com/": _redirect("http://example.com/legado"),
            "http://example.com/legado": FakeResponse(body=b"legado"),
        }
    )

    page = _fetcher(server).fetch(parse_target("https://example.com/"), OPTIONS)

    assert page.final_url == "http://example.com/legado"
    assert page.tls_verified is None
    assert page.notes == ("Redirecionamento de HTTPS para HTTP: http://example.com/legado é servido sem criptografia",)


def test_www_variant_is_inside_the_site() -> None:
    server = FakeServer(
        {
            "https://example.com/": _redirect("https://www.example.com/"),
            "https://www.example.com/": FakeResponse(body=b"x"),
        }
    )

    page = _fetcher(server).fetch(parse_target("example.com"), OPTIONS)

    assert page.final_url == "https://www.example.com/"


@pytest.mark.parametrize("location", ["https://evil.example.net/", "ftp://example.com/", "https://user:x@example.com/"])
def test_redirects_outside_the_site_are_not_followed(location: str) -> None:
    server = FakeServer({"https://example.com/": _redirect(location)})

    page = _fetcher(server).fetch(parse_target("example.com"), OPTIONS)

    assert len(server.requests) == 1
    assert page.status == 301
    assert "não foi seguido: fora do site do alvo" in page.notes[0]


def test_redirect_limit_is_enforced() -> None:
    server = FakeServer({"https://example.com/": _redirect("/a"), "https://example.com/a": _redirect("/b")})
    options = FingerprintOptions(timeout=5, max_bytes=16 * 1_024, max_redirects=1)

    page = _fetcher(server).fetch(parse_target("example.com"), options)

    assert len(server.requests) == 2
    assert page.final_url == "https://example.com/a"
    assert "Limite de 1 redirecionamento(s) atingido" in page.notes[0]


def test_large_body_is_truncated_not_rejected() -> None:
    server = FakeServer({"https://example.com/": FakeResponse(body=b"a" * 50_000)})

    page = _fetcher(server).fetch(parse_target("example.com"), OPTIONS)

    assert page.body_bytes == 16 * 1_024
    assert page.truncated
    assert "Corpo analisado parcialmente: limite de 16 KiB" in page.notes


def test_body_exactly_at_limit_is_not_truncated() -> None:
    response = FakeResponse(body=b"a" * 1_024)

    body, reason = read_up_to(response, 1_024, deadline=10.0, monotonic=SteppingMonotonic())

    assert (len(body), reason) == (1_024, "")


def test_slow_body_is_kept_partially() -> None:
    body, reason = read_up_to(
        FakeResponse(body=b"a" * 200_000), 400_000, deadline=1.5, monotonic=SteppingMonotonic(1.0)
    )

    assert 0 < len(body) < 200_000
    assert reason == "tempo esgotado durante a leitura"


def test_tls_no_verify_is_passed_and_reported() -> None:
    server = FakeServer({"https://example.com/": FakeResponse(body=b"x")})
    options = FingerprintOptions(timeout=5, max_bytes=16 * 1_024, verify_tls=False)

    page = _fetcher(server).fetch(parse_target("example.com"), options)

    assert server.requests[0][3] is False
    assert page.tls_verified is False
    assert "Certificado TLS não validado (--tls-no-verify)" in page.notes


def test_plain_http_has_no_tls_status() -> None:
    server = FakeServer({"http://example.com/": FakeResponse(body=b"x")})

    assert _fetcher(server).fetch(parse_target("http://example.com/"), OPTIONS).tls_verified is None


@pytest.mark.parametrize(
    ("failure", "error_type", "message"),
    [
        (ssl.SSLCertVerificationError("certificate verify failed"), TlsVerificationError, "--tls-no-verify"),
        (ssl.SSLError("handshake"), NetworkError, "Falha TLS"),
        (TimeoutError(), RequestTimeoutError, "Tempo esgotado"),
        (ConnectionRefusedError(111, "Connection refused"), NetworkError, "Connection refused"),
    ],
)
def test_network_failures_are_translated(failure: BaseException, error_type: type[NetworkError], message: str) -> None:
    server = FakeServer(failures={"https://example.com/": failure})

    with pytest.raises(error_type, match=message):
        _fetcher(server).fetch(parse_target("example.com"), OPTIONS)
    assert server.closed == 1


def test_headers_are_sanitized_and_limited() -> None:
    headers = [("X-Test", "a\x1bb"), *((f"X-{index}", "v") for index in range(150))]
    server = FakeServer({"https://example.com/": FakeResponse(headers=headers)})

    page = _fetcher(server).fetch(parse_target("example.com"), OPTIONS)

    assert page.header("x-test") == "a\\x1bb"
    assert len(page.headers) == 100


@pytest.mark.parametrize(
    ("body", "content_type", "charset"),
    [
        (b"", "text/html; charset=ISO-8859-1", "iso8859-1"),
        (b'<meta charset="windows-1252">', "text/html", "cp1252"),
        (b'<meta http-equiv="Content-Type" content="text/html; charset=latin1">', "text/html", "iso8859-1"),
        (b"", "text/html; charset=inexistente", "utf-8"),
        (b"", "text/html", "utf-8"),
    ],
)
def test_charset_detection(body: bytes, content_type: str, charset: str) -> None:
    assert detect_charset(body, content_type) == charset


def test_latin1_body_is_decoded() -> None:
    server = FakeServer(
        {
            "https://example.com/": FakeResponse(
                body="ação".encode("latin-1"), headers=[("Content-Type", "text/html; charset=iso-8859-1")]
            )
        }
    )

    assert _fetcher(server).fetch(parse_target("example.com"), OPTIONS).body == "ação"


def test_tls_context_validates_by_default() -> None:
    assert tls_context(verify=True).verify_mode is ssl.CERT_REQUIRED
    assert tls_context(verify=True).check_hostname
    assert tls_context(verify=False).verify_mode is ssl.CERT_NONE


@pytest.mark.parametrize("location", ["http://[", "//[", "http://a]b/"])
def test_malformed_redirect_target_is_not_followed(location: str) -> None:
    assert redirect_target(parse_target("https://example.com/"), location) is None

from __future__ import annotations

import http.client
import ssl

import pytest

from tests.fakes import FakeResponse, FakeServer, SteppingMonotonic
from url_collector import USER_AGENT
from url_collector.domain.errors import NetworkError, ProtocolError, QueryTimeoutError
from url_collector.infrastructure.https_text import HttpsTextFetcher, error_detail, parse_https_url

TRUSTED = frozenset({"archive.org"})
START = "https://web.archive.org/cdx/search/cdx?url=example.com"


def _fetcher(server: FakeServer, step: float = 0.0) -> HttpsTextFetcher:
    return HttpsTextFetcher(
        user_agent=USER_AGENT,
        trusted_domains=TRUSTED,
        connection_factory=server.connect,
        monotonic=SteppingMonotonic(step),
    )


def _redirect(location: str, status: int = 302) -> FakeResponse:
    return FakeResponse(status, b"corpo ignorado", [("Location", location)])


def test_text_is_returned_with_safe_headers() -> None:
    server = FakeServer({START: FakeResponse(body=b"https://example.com/\n")})

    document = _fetcher(server).fetch_text(START, timeout=5, max_bytes=1_000)

    assert document.text == "https://example.com/\n"
    assert document.url == START
    assert not document.truncated
    url, headers = server.requests[0]
    assert url == START
    assert headers == {"Accept": "text/plain", "Accept-Encoding": "identity", "User-Agent": USER_AGENT}
    assert server.closed == 1


def test_user_agent_is_plain_ascii_and_generic() -> None:
    assert USER_AGENT.isascii()
    assert USER_AGENT.isprintable()
    assert "@" not in USER_AGENT


def test_redirect_inside_archive_org_is_followed() -> None:
    final = "https://archive.org/cdx?x=1"
    redirect = _redirect(final, 301)
    server = FakeServer({START: redirect, final: FakeResponse(body=b"ok")})

    document = _fetcher(server).fetch_text(START, timeout=5, max_bytes=100)

    assert document.url == final
    assert redirect.reads == 0
    assert server.closed == 2


def test_relative_redirect_stays_on_origin() -> None:
    target = "https://web.archive.org/cdx/search/other"
    server = FakeServer({START: _redirect("/cdx/search/other"), target: FakeResponse(body=b"x")})

    assert _fetcher(server).fetch_text(START, timeout=5, max_bytes=100).url == target


@pytest.mark.parametrize(
    ("location", "message"),
    [
        ("https://example.com/", "fora da lista confiável"),
        ("https://notarchive.org/", "fora da lista confiável"),
        ("https://archive.org.evil.test/", "fora da lista confiável"),
        ("http://web.archive.org/cdx", "Somente URLs HTTPS"),
        ("https://[", "inválid"),
        ("//[", "inválid"),
        ("https://user:senha@web.archive.org/", "credenciais"),
        ("", "sem destino"),
    ],
)
def test_unsafe_redirects_are_refused(location: str, message: str) -> None:
    server = FakeServer({START: _redirect(location)})

    with pytest.raises(ProtocolError, match=message):
        _fetcher(server).fetch_text(START, timeout=5, max_bytes=100)


def test_redirect_loop_is_bounded() -> None:
    server = FakeServer({START: _redirect(START)})

    with pytest.raises(NetworkError, match="Mais de 3 redirecionamentos"):
        _fetcher(server).fetch_text(START, timeout=5, max_bytes=100)
    assert len(server.requests) == 4


@pytest.mark.parametrize(
    ("status", "body", "message"),
    [
        (429, b"", "limitou a taxa"),
        (503, b"<html><body><h1>Service\nUnavailable</h1></body></html>", "HTTP 503: Service Unavailable$"),
        (404, b"", "HTTP 404$"),
        (403, b"x" * 10_000, "HTTP 403: x+\\.\\.\\.$"),
    ],
)
def test_http_errors_are_translated(status: int, body: bytes, message: str) -> None:
    server = FakeServer({START: FakeResponse(status, body)})

    with pytest.raises(NetworkError, match=message):
        _fetcher(server).fetch_text(START, timeout=5, max_bytes=100_000)


def test_error_detail_is_sanitized() -> None:
    assert error_detail(b"<p>erro\x1b[31m vermelho</p>") == "erro\\x1b[31m vermelho"
    assert error_detail(b"") == ""


def test_error_detail_prefers_the_page_title() -> None:
    page = (
        b"<html><head><title>Internet Archive:\n Temporarily Offline</title>"
        b"<style>p{font-size:24px;}</style></head><body><img src='data:x'></body></html>"
    )

    assert error_detail(page) == "Internet Archive: Temporarily Offline"
    assert error_detail(b"<style>p{x}</style><script>alert(1)</script><p>Erro</p>") == "Erro"


def test_oversized_response_is_truncated_not_refused() -> None:
    server = FakeServer({START: FakeResponse(body=b"a\n" * 1_000)})

    document = _fetcher(server).fetch_text(START, timeout=5, max_bytes=101)

    assert document.truncated
    assert len(document.body) == 101


def test_deadline_covers_the_whole_exchange() -> None:
    server = FakeServer({START: FakeResponse(body=b"x" * 200_000)})

    with pytest.raises(QueryTimeoutError):
        _fetcher(server, step=3.0).fetch_text(START, timeout=5, max_bytes=1_000_000)


def test_connection_receives_the_remaining_time() -> None:
    server = FakeServer({START: FakeResponse(body=b"x")})

    _fetcher(server, step=1.0).fetch_text(START, timeout=10, max_bytes=100)

    assert server.timeouts == [9.0]


@pytest.mark.parametrize(
    ("failure", "message"),
    [
        (ssl.SSLCertVerificationError(1, "x"), "Certificado TLS de web.archive.org inválido"),
        (ssl.SSLError(1, "x"), "Falha TLS com web.archive.org"),
        (TimeoutError(), "Tempo esgotado na comunicação"),
        (ConnectionRefusedError(111, "Connection refused"), "Connection refused"),
        (http.client.RemoteDisconnected("x"), "RemoteDisconnected"),
    ],
)
def test_transport_failures_are_network_errors(failure: BaseException, message: str) -> None:
    server = FakeServer(failures={START: failure})

    with pytest.raises(NetworkError, match=message):
        _fetcher(server).fetch_text(START, timeout=5, max_bytes=100)
    assert server.closed == 1


def test_keyboard_interrupt_is_not_swallowed_and_closes_the_connection() -> None:
    server = FakeServer(failures={START: KeyboardInterrupt()})

    with pytest.raises(KeyboardInterrupt):
        _fetcher(server).fetch_text(START, timeout=5, max_bytes=100)
    assert server.closed == 1


@pytest.mark.parametrize("url", ["http://web.archive.org/", "ftp://x/", "https://", "https://h:abc/"])
def test_only_valid_https_urls_are_accepted(url: str) -> None:
    with pytest.raises(ProtocolError):
        parse_https_url(url)


def test_trust_is_by_domain_suffix() -> None:
    fetcher = _fetcher(FakeServer())

    assert fetcher.is_trusted("web.archive.org")
    assert fetcher.is_trusted("ARCHIVE.ORG.")
    assert not fetcher.is_trusted("evilarchive.org")

from __future__ import annotations

import http.client
import ssl

import pytest

from asn_explorer import USER_AGENT
from asn_explorer.domain.errors import (
    NetworkError,
    ProtocolError,
    QueryTimeoutError,
    ResourceNotFoundError,
    ResponseTooLargeError,
)
from asn_explorer.infrastructure.https_json import HttpsJsonFetcher, parse_https_url
from tests.fakes import FakeResponse, FakeServer, SteppingMonotonic

TRUSTED = frozenset({"arin.net", "apnic.net", "registro.br"})
START = "https://rdap.arin.net/registry/autnum/1"


def _fetcher(server: FakeServer, step: float = 0.0) -> HttpsJsonFetcher:
    return HttpsJsonFetcher(
        user_agent=USER_AGENT,
        trusted_domains=TRUSTED,
        connection_factory=server.connect,
        monotonic=SteppingMonotonic(step),
    )


def _redirect(location: str, status: int = 303) -> FakeResponse:
    return FakeResponse(status, b"corpo ignorado", [("Location", location)])


def test_json_is_returned_with_safe_headers() -> None:
    server = FakeServer({START: FakeResponse(body=b'{"ok": true}')})

    document = _fetcher(server).fetch_json(START, timeout=5, max_bytes=1_000, accept="application/rdap+json")

    assert document.payload == {"ok": True}
    assert document.url == START
    url, headers = server.requests[0]
    assert url == START
    assert headers == {"Accept": "application/rdap+json", "Accept-Encoding": "identity", "User-Agent": USER_AGENT}
    assert server.closed == 1


def test_user_agent_is_plain_ascii() -> None:
    assert USER_AGENT.isascii()
    assert USER_AGENT.isprintable()


def test_redirects_inside_trusted_domains_are_followed() -> None:
    final = "https://jpnic.rdap.apnic.net/autnum/1"
    redirect = _redirect("https://rdap.apnic.net/autnum/1")
    server = FakeServer(
        {
            START: redirect,
            "https://rdap.apnic.net/autnum/1": _redirect("https://jpnic.rdap.apnic.net/autnum/1", 301),
            final: FakeResponse(body=b"[]"),
        }
    )

    document = _fetcher(server).fetch_json(START, timeout=5, max_bytes=1_000)

    assert document.url == final
    assert document.payload == []
    assert redirect.reads == 0
    assert server.closed == 3


def test_relative_redirect_stays_on_origin() -> None:
    server = FakeServer(
        {START: _redirect("/registry/autnum/2"), "https://rdap.arin.net/registry/autnum/2": FakeResponse()}
    )

    assert _fetcher(server).fetch_json(START, timeout=5, max_bytes=100).url.endswith("/autnum/2")


@pytest.mark.parametrize(
    ("location", "message"),
    [
        ("https://evil.example/autnum/1", "fora da lista confiável"),
        ("https://notarin.net/autnum/1", "fora da lista confiável"),
        ("https://arin.net.evil.example/x", "fora da lista confiável"),
        ("http://rdap.arin.net/registry/autnum/1", "Somente URLs HTTPS"),
        ("https://[", "inválid"),
        ("//[", "inválid"),
        ("https://user:senha@rdap.arin.net/", "credenciais"),
        ("", "sem destino"),
    ],
)
def test_unsafe_redirects_are_refused(location: str, message: str) -> None:
    server = FakeServer({START: _redirect(location)})

    with pytest.raises(ProtocolError, match=message):
        _fetcher(server).fetch_json(START, timeout=5, max_bytes=100)


def test_redirect_loop_is_bounded() -> None:
    server = FakeServer({START: _redirect(START)})

    with pytest.raises(NetworkError, match="Mais de 3 redirecionamentos"):
        _fetcher(server).fetch_json(START, timeout=5, max_bytes=100)
    assert len(server.requests) == 4


@pytest.mark.parametrize(
    ("status", "error", "message"),
    [
        (404, ResourceNotFoundError, "HTTP 404"),
        (429, NetworkError, "limitou a taxa"),
        (503, NetworkError, "HTTP 503"),
    ],
)
def test_http_errors_are_translated(status: int, error: type[Exception], message: str) -> None:
    server = FakeServer({START: FakeResponse(status)})

    with pytest.raises(error, match=message):
        _fetcher(server).fetch_json(START, timeout=5, max_bytes=100)


def test_invalid_json_is_protocol_error() -> None:
    server = FakeServer({START: FakeResponse(body=b"<html>")})

    with pytest.raises(ProtocolError, match="JSON inválida"):
        _fetcher(server).fetch_json(START, timeout=5, max_bytes=100)


def test_deeply_nested_json_is_protocol_error() -> None:
    server = FakeServer({START: FakeResponse(body=b"[" * 200_000 + b"]" * 200_000)})

    with pytest.raises(ProtocolError, match="JSON inválida"):
        _fetcher(server).fetch_json(START, timeout=5, max_bytes=1_000_000)


def test_oversized_response_is_refused() -> None:
    server = FakeServer({START: FakeResponse(body=b"[" + b"1," * 1_000 + b"1]")})

    with pytest.raises(ResponseTooLargeError, match="limite de 100 bytes"):
        _fetcher(server).fetch_json(START, timeout=5, max_bytes=100)


def test_deadline_covers_the_whole_exchange() -> None:
    server = FakeServer({START: FakeResponse(body=b"{}")})

    with pytest.raises(QueryTimeoutError):
        _fetcher(server, step=3.0).fetch_json(START, timeout=5, max_bytes=100)


@pytest.mark.parametrize(
    ("failure", "message"),
    [
        (ssl.SSLCertVerificationError(1, "x"), "Certificado TLS de rdap.arin.net inválido"),
        (ssl.SSLError(1, "x"), "Falha TLS com rdap.arin.net"),
        (TimeoutError(), "Tempo esgotado na comunicação"),
        (ConnectionRefusedError(111, "Connection refused"), "Connection refused"),
        (http.client.RemoteDisconnected("x"), "RemoteDisconnected"),
    ],
)
def test_transport_failures_are_network_errors(failure: BaseException, message: str) -> None:
    server = FakeServer(failures={START: failure})

    with pytest.raises(NetworkError, match=message):
        _fetcher(server).fetch_json(START, timeout=5, max_bytes=100)
    assert server.closed == 1


@pytest.mark.parametrize("url", ["http://rdap.arin.net/", "ftp://x/", "https://", "https://h:abc/"])
def test_only_valid_https_urls_are_accepted(url: str) -> None:
    with pytest.raises(ProtocolError):
        parse_https_url(url)


def test_trust_is_by_domain_suffix() -> None:
    fetcher = _fetcher(FakeServer())

    assert fetcher.is_trusted("rdap.arin.net")
    assert fetcher.is_trusted("ARIN.NET.")
    assert fetcher.is_trusted("krnic.rdap.apnic.net")
    assert not fetcher.is_trusted("evilarin.net")
    assert not fetcher.is_trusted("registro.br.evil.example")

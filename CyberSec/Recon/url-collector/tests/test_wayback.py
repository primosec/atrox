from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

from tests.fakes import FakeResponse, FakeServer, SteppingMonotonic
from url_collector import USER_AGENT
from url_collector.domain.hosts import DomainScope
from url_collector.infrastructure.https_text import HttpsTextFetcher
from url_collector.infrastructure.wayback import (
    MAX_RESPONSE_BYTES,
    TRUSTED_DOMAINS,
    WAYBACK_CDX,
    WaybackArchive,
    response_budget,
)

SCOPE = DomainScope("example.com")


def _archive(server: FakeServer) -> WaybackArchive:
    fetcher = HttpsTextFetcher(
        user_agent=USER_AGENT,
        trusted_domains=TRUSTED_DOMAINS,
        connection_factory=server.connect,
        monotonic=SteppingMonotonic(),
    )
    return WaybackArchive(fetcher)


def test_query_asks_only_for_the_minimum() -> None:
    url = WaybackArchive(HttpsTextFetcher(user_agent=USER_AGENT)).query_url(SCOPE, limit=50)
    parts = urlsplit(url)

    assert url.startswith(WAYBACK_CDX + "?")
    assert parse_qs(parts.query) == {
        "url": ["example.com"],
        "matchType": ["host"],
        "fl": ["original"],
        "collapse": ["urlkey"],
        "limit": ["50"],
    }


def test_subdomains_switch_the_match_type() -> None:
    url = WaybackArchive(HttpsTextFetcher(user_agent=USER_AGENT)).query_url(
        DomainScope("example.com", include_subdomains=True), limit=1
    )

    assert "matchType=domain" in url


def test_lines_are_returned_up_to_the_limit() -> None:
    archive = _archive(FakeServer())
    url = archive.query_url(SCOPE, limit=2)
    server = FakeServer({url: FakeResponse(body=b"https://example.com/a\r\n\r\n  http://example.com:80/b \nx\n")})

    batch = _archive(server).collect(SCOPE, limit=2, timeout=10)

    assert batch.lines == ("https://example.com/a", "http://example.com:80/b")
    assert batch.url == url
    assert not batch.truncated


def test_truncated_response_drops_the_partial_line() -> None:
    url = _archive(FakeServer()).query_url(SCOPE, limit=1)
    body = b"https://example.com/a\n" + b"https://example.com/" + b"b" * 5_000
    server = FakeServer({url: FakeResponse(body=body)})

    batch = _archive(server).collect(SCOPE, limit=1, timeout=10)

    assert batch.truncated
    assert batch.lines == ("https://example.com/a",)


def test_response_budget_follows_the_limit() -> None:
    assert response_budget(10) == 21_000
    assert response_budget(50_000) == MAX_RESPONSE_BYTES

from __future__ import annotations

from urllib.parse import urlencode

from url_collector.application.contracts import ArchiveBatch
from url_collector.domain.hosts import DomainScope
from url_collector.infrastructure.https_text import TextFetcher

WAYBACK_CDX = "https://web.archive.org/cdx/search/cdx"
TRUSTED_DOMAINS = frozenset({"archive.org"})
BYTES_PER_LINE = 2_100
MAX_RESPONSE_BYTES = 16 * 1_024 * 1_024


class WaybackArchive:
    def __init__(self, fetcher: TextFetcher, *, endpoint: str = WAYBACK_CDX) -> None:
        self._fetcher = fetcher
        self._endpoint = endpoint

    def query_url(self, scope: DomainScope, *, limit: int) -> str:
        query = urlencode(
            {
                "url": scope.domain,
                "matchType": "domain" if scope.include_subdomains else "host",
                "fl": "original",
                "collapse": "urlkey",
                "limit": str(limit),
            }
        )
        return f"{self._endpoint}?{query}"

    def collect(self, scope: DomainScope, *, limit: int, timeout: float) -> ArchiveBatch:
        document = self._fetcher.fetch_text(
            self.query_url(scope, limit=limit), timeout=timeout, max_bytes=response_budget(limit)
        )
        text = document.text
        if document.truncated:
            text = text[: text.rfind("\n") + 1]
        lines = tuple(line.strip() for line in text.splitlines() if line.strip())
        return ArchiveBatch(lines[:limit], document.url, document.truncated)


def response_budget(limit: int) -> int:
    return min(MAX_RESPONSE_BYTES, limit * BYTES_PER_LINE)

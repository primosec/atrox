from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from tech_fingerprint.application.options import FingerprintOptions
from tech_fingerprint.application.service import FingerprintService
from tech_fingerprint.domain.errors import NetworkError
from tech_fingerprint.domain.page import Page
from tech_fingerprint.domain.target import WebTarget
from tech_fingerprint.infrastructure.http_fetcher import ConnectionLike, ResponseLike
from tech_fingerprint.infrastructure.signature_loader import load_technologies

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
HTML = "text/html; charset=utf-8"


class FixedClock:
    def __init__(self, step: timedelta = timedelta(milliseconds=250)) -> None:
        self._current = NOW
        self._step = step

    def now(self) -> datetime:
        value = self._current
        self._current += self._step
        return value


def make_page(
    *,
    headers: Sequence[tuple[str, str]] = (),
    body: str = "",
    status: int = 200,
    content_type: str = HTML,
    final_url: str = "https://example.com/",
    tls_verified: bool | None = True,
    notes: tuple[str, ...] = (),
) -> Page:
    all_headers = (("content-type", content_type), *((name.lower(), value) for name, value in headers))
    return Page(
        requested_url="https://example.com/",
        final_url=final_url,
        status=status,
        reason="OK",
        headers=tuple(all_headers),
        body=body,
        body_bytes=len(body.encode("utf-8")),
        content_type=content_type,
        tls_verified=tls_verified,
        notes=notes,
    )


class FakeFetcher:
    def __init__(self, page: Page | None = None, error: NetworkError | None = None) -> None:
        self.page = page or make_page()
        self.error = error
        self.calls: list[tuple[WebTarget, FingerprintOptions]] = []

    def fetch(self, target: WebTarget, options: FingerprintOptions) -> Page:
        self.calls.append((target, options))
        if self.error is not None:
            raise self.error
        return self.page


def build_service(fetcher: FakeFetcher | None = None) -> FingerprintService:
    return FingerprintService(fetcher or FakeFetcher(), load_technologies(), FixedClock())


class FakeResponse:
    def __init__(
        self,
        status: int = 200,
        body: bytes = b"",
        headers: Sequence[tuple[str, str]] = (("Content-Type", HTML),),
        reason: str = "OK",
    ) -> None:
        self._status = status
        self._reason = reason
        self._headers = list(headers)
        self._body = body
        self._offset = 0

    @property
    def status(self) -> int:
        return self._status

    @property
    def reason(self) -> str:
        return self._reason

    def getheaders(self) -> list[tuple[str, str]]:
        return list(self._headers)

    def read(self, amount: int | None = None, /) -> bytes:
        end = len(self._body) if amount is None else self._offset + amount
        chunk = self._body[self._offset : end]
        self._offset += len(chunk)
        return chunk


@dataclass
class FakeServer:
    responses: Mapping[str, FakeResponse] = field(default_factory=dict)
    failures: Mapping[str, BaseException] = field(default_factory=dict)
    requests: list[tuple[str, str, dict[str, str], bool]] = field(default_factory=list)
    closed: int = 0

    def connect(self, target: WebTarget, timeout: float, verify_tls: bool) -> ConnectionLike:
        return FakeConnection(self, target, verify_tls)


class FakeConnection:
    def __init__(self, server: FakeServer, target: WebTarget, verify_tls: bool) -> None:
        self._server = server
        self._target = target
        self._verify_tls = verify_tls

    def request(self, method: str, url: str, *, headers: Mapping[str, str]) -> None:
        self._server.requests.append((method, self._target.url, dict(headers), self._verify_tls))
        failure = self._server.failures.get(self._target.url)
        if failure is not None:
            raise failure

    def getresponse(self) -> ResponseLike:
        return self._server.responses[self._target.url]

    def close(self) -> None:
        self._server.closed += 1


class SteppingMonotonic:
    def __init__(self, step: float = 0.0) -> None:
        self._value = 0.0
        self._step = step

    def __call__(self) -> float:
        self._value += self._step
        return self._value

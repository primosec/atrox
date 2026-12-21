from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from url_collector.application.contracts import ArchiveBatch
from url_collector.application.service import CollectorService
from url_collector.domain.errors import SourceError
from url_collector.domain.hosts import DomainScope
from url_collector.infrastructure.export_file import PrivateExportWriter
from url_collector.infrastructure.https_text import ConnectionLike, ResponseLike, TextDocument
from url_collector.infrastructure.local_file import LocalTextFileReader
from url_collector.infrastructure.wayback import WaybackArchive

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
PROTECTED_ROOT = Path(__file__).resolve().parent.parent


class FixedClock:
    def __init__(self, step: timedelta = timedelta(milliseconds=250)) -> None:
        self._current = NOW
        self._step = step

    def now(self) -> datetime:
        value = self._current
        self._current += self._step
        return value


@dataclass
class FakeArchive:
    lines: Sequence[str] = ()
    truncated: bool = False
    error: SourceError | None = None
    on_collect: Callable[[], None] | None = None
    calls: list[tuple[str, bool, int, float]] = field(default_factory=list)

    def query_url(self, scope: DomainScope, *, limit: int) -> str:
        return WaybackArchive(_NoFetcher()).query_url(scope, limit=limit)

    def collect(self, scope: DomainScope, *, limit: int, timeout: float) -> ArchiveBatch:
        self.calls.append((scope.domain, scope.include_subdomains, limit, timeout))
        if self.on_collect is not None:
            self.on_collect()
        if self.error is not None:
            raise self.error
        return ArchiveBatch(tuple(self.lines[:limit]), self.query_url(scope, limit=limit), self.truncated)


class _NoFetcher:
    def fetch_text(self, url: str, *, timeout: float, max_bytes: int) -> TextDocument:
        raise AssertionError("consulta inesperada")


def build_service(archive: FakeArchive | None = None) -> CollectorService:
    return CollectorService(
        LocalTextFileReader(), archive or FakeArchive(), PrivateExportWriter(PROTECTED_ROOT), FixedClock()
    )


def write_input(directory: Path, text: str, name: str = "entrada.txt") -> Path:
    path = directory / name
    path.write_text(text, encoding="utf-8")
    return path


class FakeResponse:
    def __init__(self, status: int = 200, body: bytes = b"", headers: Sequence[tuple[str, str]] = ()) -> None:
        self._status = status
        self._body = body
        self._headers = list(headers)
        self._offset = 0
        self.reads = 0

    @property
    def status(self) -> int:
        return self._status

    def getheaders(self) -> list[tuple[str, str]]:
        return list(self._headers)

    def read(self, amount: int | None = None, /) -> bytes:
        self.reads += 1
        end = len(self._body) if amount is None else self._offset + amount
        chunk = self._body[self._offset : end]
        self._offset += len(chunk)
        return chunk


@dataclass
class FakeServer:
    responses: Mapping[str, FakeResponse] = field(default_factory=dict)
    failures: Mapping[str, BaseException] = field(default_factory=dict)
    requests: list[tuple[str, dict[str, str]]] = field(default_factory=list)
    timeouts: list[float] = field(default_factory=list)
    closed: int = 0

    def connect(self, host: str, port: int, timeout: float) -> ConnectionLike:
        self.timeouts.append(timeout)
        return FakeConnection(self, host, port)


class FakeConnection:
    def __init__(self, server: FakeServer, host: str, port: int) -> None:
        self._server = server
        self._authority = host if port == 443 else f"{host}:{port}"
        self._url = ""

    def request(self, method: str, url: str, *, headers: Mapping[str, str]) -> None:
        self._url = f"https://{self._authority}{url}"
        self._server.requests.append((self._url, dict(headers)))
        failure = self._server.failures.get(self._url)
        if failure is not None:
            raise failure

    def getresponse(self) -> ResponseLike:
        return self._server.responses[self._url]

    def close(self) -> None:
        self._server.closed += 1


class SteppingMonotonic:
    def __init__(self, step: float = 0.0) -> None:
        self._value = 0.0
        self._step = step

    def __call__(self) -> float:
        self._value += self._step
        return self._value

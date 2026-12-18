from __future__ import annotations

import ipaddress
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from asn_explorer.application.service import ExplorerService
from asn_explorer.domain.errors import ExplorerError
from asn_explorer.domain.registry import RegistryRecord
from asn_explorer.domain.result import Section
from asn_explorer.domain.routing import (
    AnnouncedPrefix,
    IpOrigin,
    Neighbour,
    NeighbourPosition,
    NeighbourReport,
    PrefixReport,
    RoutingOverview,
)
from asn_explorer.infrastructure.https_json import ConnectionLike, ResponseLike
from asn_explorer.infrastructure.json_payload import JsonDocument

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
DIRECTORY_URL = "https://directory.test/rdap/asn.json"
ROUTING_BASE = "https://routing.test/data/"


class FixedClock:
    def __init__(self, step: timedelta = timedelta(milliseconds=500)) -> None:
        self._current = NOW
        self._step = step

    def now(self) -> datetime:
        value = self._current
        self._current += self._step
        return value


def make_record(asn: int = 13335) -> RegistryRecord:
    return RegistryRecord(
        asn=asn,
        rdap_url=f"https://rdap.arin.net/registry/autnum/{asn}",
        registry="ARIN",
        handle=f"AS{asn}",
        name="EXAMPLENET",
        first_asn=asn,
        last_asn=asn,
        country="US",
        statuses=("active",),
        registered_at=datetime(2010, 7, 14, 22, 35, tzinfo=UTC),
        last_changed_at=datetime(2017, 2, 17, 23, 4, tzinfo=UTC),
        organization="Example Networks, Inc.",
        abuse_emails=("abuse@example.net",),
        whois_server="whois.arin.net",
    )


def make_prefixes(*texts: str, withdrawn: Sequence[str] = ()) -> PrefixReport:
    prefixes = tuple(AnnouncedPrefix(ipaddress.ip_network(text), True) for text in texts)
    gone = tuple(AnnouncedPrefix(ipaddress.ip_network(text), False) for text in withdrawn)
    return PrefixReport(prefixes + gone, "2026-12-04T00:00:00", "2026-12-18T00:00:00")


def make_neighbours(*items: tuple[int, NeighbourPosition, int]) -> NeighbourReport:
    return NeighbourReport(
        tuple(Neighbour(asn, position, power, power, 0) for asn, position, power in items), "2026-12-17T00:00:00"
    )


@dataclass
class FakeRegistry:
    record: RegistryRecord | None = None
    error: ExplorerError | None = None
    calls: list[int] = field(default_factory=list)

    @property
    def directory_url(self) -> str:
        return DIRECTORY_URL

    def autnum(self, asn: int, *, timeout: float) -> RegistryRecord:
        self.calls.append(asn)
        if self.error is not None:
            raise self.error
        return self.record or make_record(asn)


@dataclass
class FakeRouting:
    origin_result: IpOrigin | None = None
    overview_result: RoutingOverview = field(
        default_factory=lambda: RoutingOverview("EXAMPLENET - Example Networks, Inc.", True, "Assigned by ARIN")
    )
    prefixes_result: PrefixReport = field(
        default_factory=lambda: make_prefixes("192.0.2.0/24", "198.51.100.0/24", "2001:db8::/32")
    )
    neighbours_result: NeighbourReport = field(
        default_factory=lambda: make_neighbours((64_500, NeighbourPosition.LEFT, 900))
    )
    errors: Mapping[Section, ExplorerError] = field(default_factory=dict)
    calls: list[tuple[Section, str]] = field(default_factory=list)

    def endpoint(self, section: Section) -> str:
        return f"{ROUTING_BASE}{section.value}"

    def url_for(self, section: Section, resource: str) -> str:
        return f"{self.endpoint(section)}?resource={resource}"

    def origin(self, address: str, *, timeout: float) -> IpOrigin:
        self._record(Section.ORIGIN, address)
        return self.origin_result or IpOrigin(address, "1.1.1.0/24", (13335,))

    def overview(self, asn: int, *, timeout: float) -> RoutingOverview:
        self._record(Section.OVERVIEW, str(asn))
        return self.overview_result

    def announced_prefixes(self, asn: int, *, timeout: float) -> PrefixReport:
        self._record(Section.PREFIXES, str(asn))
        return self.prefixes_result

    def neighbours(self, asn: int, *, timeout: float) -> NeighbourReport:
        self._record(Section.NEIGHBOURS, str(asn))
        return self.neighbours_result

    def _record(self, section: Section, resource: str) -> None:
        self.calls.append((section, resource))
        error = self.errors.get(section)
        if error is not None:
            raise error


def build_service(registry: FakeRegistry | None = None, routing: FakeRouting | None = None) -> ExplorerService:
    return ExplorerService(registry or FakeRegistry(), routing or FakeRouting(), FixedClock())


@dataclass
class FakeJsonFetcher:
    documents: Mapping[str, object] = field(default_factory=dict)
    final_urls: Mapping[str, str] = field(default_factory=dict)
    errors: Mapping[str, ExplorerError] = field(default_factory=dict)
    calls: list[tuple[str, int, str]] = field(default_factory=list)

    def fetch_json(self, url: str, *, timeout: float, max_bytes: int, accept: str = "application/json") -> JsonDocument:
        self.calls.append((url, max_bytes, accept))
        error = self.errors.get(url)
        if error is not None:
            raise error
        return JsonDocument(self.final_urls.get(url, url), self.documents[url])


class FakeResponse:
    def __init__(self, status: int = 200, body: bytes = b"{}", headers: Sequence[tuple[str, str]] = ()) -> None:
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
    closed: int = 0

    def connect(self, host: str, port: int, timeout: float) -> ConnectionLike:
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

from __future__ import annotations

import logging
import threading
from collections.abc import Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from atrox_recon.application.cancellation import CancellationToken
from atrox_recon.application.context import RunContext
from atrox_recon.application.service import ReconService
from atrox_recon.config.settings import ReconConfig
from atrox_recon.domain.dns import DnsRecord, DnsResponse, DnsStatus, RecordType
from atrox_recon.domain.intel import CertificateInfo, HttpResponseInfo, TlsHandshake

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)
RESOLVER = "192.0.2.53"
BOOTSTRAP = "https://rdap.test/bootstrap/"


class FixedClock:
    def __init__(self, moment: datetime = NOW) -> None:
        self.moment = moment

    def now(self) -> datetime:
        return self.moment


def record(name: str, rtype: RecordType, value: str, ttl: int = 300) -> DnsRecord:
    return DnsRecord(name, rtype, ttl, value)


class FakeResolver:
    def __init__(self) -> None:
        self.answers: dict[tuple[str, RecordType], DnsResponse | Exception] = {}
        self.calls: list[tuple[str, RecordType]] = []
        self._lock = threading.Lock()

    @property
    def server(self) -> str:
        return RESOLVER

    def add(self, name: str, rtype: RecordType, *values: str, ttl: int = 300) -> None:
        owner = name.lower()
        records = tuple(record(owner, rtype, value, ttl) for value in values)
        self.answers[(owner, rtype)] = DnsResponse(DnsStatus.NOERROR, records)

    def set(self, name: str, rtype: RecordType, response: DnsResponse | Exception) -> None:
        self.answers[(name.lower(), rtype)] = response

    def resolve(self, name: str, rtype: RecordType, *, timeout: float) -> DnsResponse:
        if name != name.lower():
            raise AssertionError(f"consulta DNS deve chegar normalizada: {name}")
        with self._lock:
            self.calls.append((name, rtype))
        answer = self.answers.get((name, rtype), DnsResponse(DnsStatus.NOERROR))
        if isinstance(answer, Exception):
            raise answer
        return answer


class FakeJsonFetcher:
    def __init__(self, responses: dict[str, object] | None = None) -> None:
        self.responses: dict[str, object] = responses or {}
        self.calls: list[str] = []

    def fetch_json(self, url: str, *, timeout: float, max_bytes: int) -> object:
        self.calls.append(url)
        response = self.responses.get(url)
        if isinstance(response, Exception):
            raise response
        return response


class FakeDirectory:
    def __init__(self, domains: dict[str, str] | None = None, addresses: dict[str, str] | None = None) -> None:
        self.domains = domains or {}
        self.addresses = addresses or {}
        self.error: Exception | None = None

    @property
    def bootstrap_location(self) -> str:
        return BOOTSTRAP

    def domain_url(self, domain: str, *, timeout: float) -> str | None:
        if self.error is not None:
            raise self.error
        return self.domains.get(domain)

    def ip_url(self, address: str, *, timeout: float) -> str | None:
        if self.error is not None:
            raise self.error
        return self.addresses.get(address)


class FakeTlsProbe:
    def __init__(self, verified: TlsHandshake | Exception, unverified: TlsHandshake | Exception | None = None) -> None:
        self.results: dict[bool, TlsHandshake | Exception | None] = {True: verified, False: unverified}
        self.calls: list[tuple[str, int, bool]] = []

    def handshake(self, host: str, port: int, *, verify: bool, timeout: float) -> TlsHandshake:
        self.calls.append((host, port, verify))
        result = self.results[verify]
        if result is None:
            raise AssertionError("handshake inesperado")
        if isinstance(result, Exception):
            raise result
        return result


class FakeHttpProbe:
    def __init__(self, responses: dict[str, HttpResponseInfo | Exception] | None = None) -> None:
        self.responses = responses or {}
        self.calls: list[str] = []

    def fetch_headers(self, url: str, *, timeout: float) -> HttpResponseInfo:
        self.calls.append(url)
        response = self.responses.get(url)
        if response is None:
            raise AssertionError(f"URL inesperada: {url}")
        if isinstance(response, Exception):
            raise response
        return response


class FakePassiveSource:
    def __init__(self, names: Sequence[str] | Exception, name: str = "fonte de teste") -> None:
        self._names = names
        self._name = name
        self.calls: list[str] = []

    @property
    def name(self) -> str:
        return self._name

    def location(self, domain: str) -> str:
        return f"https://passive.test/?q={domain}"

    def collect(self, domain: str, *, timeout: float, max_bytes: int) -> tuple[str, ...]:
        self.calls.append(domain)
        if isinstance(self._names, Exception):
            raise self._names
        return tuple(self._names)


def certificate(
    *,
    not_after: datetime = NOW + timedelta(days=200),
    not_before: datetime = NOW - timedelta(days=10),
    names: tuple[str, ...] = ("DNS:example.com", "DNS:*.example.com"),
    self_signed: bool = False,
    algorithm: str = "sha256WithRSAEncryption",
) -> CertificateInfo:
    return CertificateInfo(
        subject="CN=example.com",
        issuer="CN=CA de Teste" if not self_signed else "CN=example.com",
        common_name="example.com",
        subject_alternative_names=names,
        not_before=not_before,
        not_after=not_after,
        serial_number="01",
        signature_algorithm=algorithm,
        sha256_fingerprint="AA:BB",
        self_signed=self_signed,
    )


def http_response(url: str, status: int = 200, headers: Sequence[tuple[str, str]] = ()) -> HttpResponseInfo:
    return HttpResponseInfo(url=url, method="HEAD", status=status, reason="OK", headers=tuple(headers))


@contextmanager
def make_context(
    resolver: FakeResolver | None = None,
    *,
    config: ReconConfig | None = None,
    token: CancellationToken | None = None,
    clock: FixedClock | None = None,
) -> Iterator[RunContext]:
    executor = ThreadPoolExecutor(max_workers=4)
    try:
        yield RunContext(
            config=config or ReconConfig(),
            resolver=resolver or FakeResolver(),
            clock=clock or FixedClock(),
            token=token or CancellationToken(),
            executor=executor,
            logger=logging.getLogger("atrox_recon.tests"),
        )
    finally:
        executor.shutdown(wait=True, cancel_futures=True)


def build_service(
    *,
    resolver: FakeResolver | None = None,
    directory: FakeDirectory | None = None,
    fetcher: FakeJsonFetcher | None = None,
    tls_probe: FakeTlsProbe | None = None,
    http_probe: FakeHttpProbe | None = None,
    passive_sources: Sequence[FakePassiveSource] = (),
    config: ReconConfig | None = None,
) -> ReconService:
    return ReconService(
        config=config or ReconConfig(),
        resolver=resolver or FakeResolver(),
        rdap_directory=directory or FakeDirectory(),
        json_fetcher=fetcher or FakeJsonFetcher(),
        tls_probe=tls_probe or FakeTlsProbe(TlsHandshake(verified=True)),
        http_probe=http_probe or FakeHttpProbe(),
        clock=FixedClock(),
        passive_sources=passive_sources,
    )


def populated_resolver() -> FakeResolver:
    resolver = FakeResolver()
    resolver.add("example.com", RecordType.A, "93.184.216.34")
    resolver.add("example.com", RecordType.AAAA, "2606:2800:220:1:248:1893:25c8:1946")
    resolver.add("example.com", RecordType.MX, "10 mail.example.com")
    resolver.add("example.com", RecordType.NS, "a.iana-servers.net", "b.iana-servers.net")
    resolver.add("example.com", RecordType.TXT, "v=spf1 -all")
    resolver.add("example.com", RecordType.SOA, "ns.icann.org noc.dns.icann.org 2024 7200 3600 1209600 3600")
    resolver.add("_dmarc.example.com", RecordType.TXT, "v=DMARC1; p=reject")
    resolver.add("mail.example.com", RecordType.A, "192.0.2.25")
    resolver.add("a.iana-servers.net", RecordType.A, "199.43.135.53")
    resolver.add("b.iana-servers.net", RecordType.A, "199.43.133.53")
    resolver.add("34.216.184.93.origin.asn.cymru.com", RecordType.TXT, "15133 | 93.184.216.0/24 | EU | ripencc | 2008")
    resolver.add("AS15133.asn.cymru.com", RecordType.TXT, "15133 | US | arin | 2000-03-30 | EDGECAST, US")
    return resolver

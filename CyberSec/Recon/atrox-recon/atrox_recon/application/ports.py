from __future__ import annotations

from datetime import datetime
from typing import Protocol

from atrox_recon.domain.dns import DnsResponse, RecordType
from atrox_recon.domain.intel import HttpResponseInfo, TlsHandshake


class DnsResolver(Protocol):
    @property
    def server(self) -> str: ...

    def resolve(self, name: str, rtype: RecordType, *, timeout: float) -> DnsResponse: ...


class JsonFetcher(Protocol):
    def fetch_json(self, url: str, *, timeout: float, max_bytes: int) -> object: ...


class RdapDirectory(Protocol):
    @property
    def bootstrap_location(self) -> str: ...

    def domain_url(self, domain: str, *, timeout: float) -> str | None: ...

    def ip_url(self, address: str, *, timeout: float) -> str | None: ...


class PassiveSubdomainSource(Protocol):
    @property
    def name(self) -> str: ...

    def location(self, domain: str) -> str: ...

    def collect(self, domain: str, *, timeout: float, max_bytes: int) -> tuple[str, ...]: ...


class TlsProbe(Protocol):
    def handshake(self, host: str, port: int, *, verify: bool, timeout: float) -> TlsHandshake: ...


class HttpProbe(Protocol):
    def fetch_headers(self, url: str, *, timeout: float) -> HttpResponseInfo: ...


class Clock(Protocol):
    def now(self) -> datetime: ...

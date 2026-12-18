from __future__ import annotations

from datetime import datetime
from typing import Protocol

from asn_explorer.domain.registry import RegistryRecord
from asn_explorer.domain.result import Section
from asn_explorer.domain.routing import IpOrigin, NeighbourReport, PrefixReport, RoutingOverview


class RegistrySource(Protocol):
    @property
    def directory_url(self) -> str: ...

    def autnum(self, asn: int, *, timeout: float) -> RegistryRecord: ...


class RoutingSource(Protocol):
    def endpoint(self, section: Section) -> str: ...

    def url_for(self, section: Section, resource: str) -> str: ...

    def origin(self, address: str, *, timeout: float) -> IpOrigin: ...

    def overview(self, asn: int, *, timeout: float) -> RoutingOverview: ...

    def announced_prefixes(self, asn: int, *, timeout: float) -> PrefixReport: ...

    def neighbours(self, asn: int, *, timeout: float) -> NeighbourReport: ...


class Clock(Protocol):
    def now(self) -> datetime: ...

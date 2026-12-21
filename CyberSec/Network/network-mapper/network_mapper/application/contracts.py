from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from network_mapper.domain.environment import HostContext, NeighborReading
from network_mapper.domain.result import ProbeOutcome, ProbeRecord
from network_mapper.domain.scope import IpAddress


@dataclass(frozen=True, slots=True)
class SweepSettings:
    rate: int
    workers: int
    timeout: float
    budget: float


@dataclass(frozen=True, slots=True)
class SweepReport:
    records: tuple[ProbeRecord, ...]
    interrupted: bool = False
    out_of_time: bool = False


@dataclass(frozen=True, slots=True)
class NameReport:
    names: Mapping[str, str] = field(default_factory=dict)
    unanswered: int = 0
    interrupted: bool = False


class Prober(Protocol):
    def probe(self, address: str, port: int, *, timeout: float) -> ProbeOutcome: ...


class Sweeper(Protocol):
    def sweep(self, probes: Iterable[tuple[str, int]], settings: SweepSettings) -> SweepReport: ...


class HostEnvironment(Protocol):
    def context(self) -> HostContext: ...

    def neighbors(self) -> NeighborReading: ...

    def source_address(self, destination: IpAddress) -> IpAddress | None: ...


class ReverseResolver(Protocol):
    def resolve(self, addresses: Sequence[str], timeout: float) -> NameReport: ...


class Clock(Protocol):
    def now(self) -> datetime: ...

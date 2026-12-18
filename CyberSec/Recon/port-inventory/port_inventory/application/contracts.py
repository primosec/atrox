from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from port_inventory.domain.result import ProbeOutcome, ProbeRecord


@dataclass(frozen=True, slots=True)
class SweepSettings:
    rate: int
    workers: int
    timeout: float
    budget: float
    banner: bool


@dataclass(frozen=True, slots=True)
class SweepReport:
    records: tuple[ProbeRecord, ...]
    interrupted: bool = False
    out_of_time: bool = False


class Prober(Protocol):
    def probe(self, address: str, port: int, *, timeout: float, banner: bool) -> ProbeOutcome: ...


class Sweeper(Protocol):
    def sweep(self, probes: Iterable[tuple[str, int]], settings: SweepSettings) -> SweepReport: ...


class Resolver(Protocol):
    def resolve(self, hostname: str) -> tuple[str, ...]: ...


class Clock(Protocol):
    def now(self) -> datetime: ...

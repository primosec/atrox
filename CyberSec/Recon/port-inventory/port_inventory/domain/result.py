from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from port_inventory.domain.scope import Scope
from port_inventory.domain.services import ServiceInfo
from port_inventory.domain.target import InventoryTarget


class PortState(Enum):
    OPEN = "open"
    CLOSED = "closed"
    FILTERED = "filtered"
    UNREACHABLE = "unreachable"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class ProbeOutcome:
    state: PortState
    banner: str = ""
    detail: str = ""


@dataclass(frozen=True, slots=True)
class ProbeRecord:
    address: str
    port: int
    outcome: ProbeOutcome


@dataclass(frozen=True, slots=True)
class OpenPort:
    port: int
    service: ServiceInfo | None = None
    banner: str = ""

    @property
    def service_name(self) -> str:
        return self.service.name if self.service else "serviço não catalogado"

    @property
    def attention(self) -> str:
        return self.service.attention if self.service else ""


@dataclass(frozen=True, slots=True)
class HostInventory:
    address: str
    open_ports: tuple[OpenPort, ...]
    closed: int = 0
    filtered: int = 0
    unreachable: int = 0
    failed: int = 0

    @property
    def tested(self) -> int:
        return len(self.open_ports) + self.closed + self.filtered + self.unreachable + self.failed

    @property
    def responded(self) -> bool:
        return bool(self.open_ports) or self.closed > 0


@dataclass(frozen=True, slots=True)
class ScanPlan:
    target: InventoryTarget
    scope: Scope | None
    host_count: int
    ports: tuple[int, ...]
    ports_origin: str
    rate: int
    workers: int
    timeout: float
    banner: bool
    minimum_seconds: float
    maximum_seconds: float
    budget: float
    notes: tuple[str, ...] = ()

    @property
    def probes(self) -> int:
        return self.host_count * len(self.ports)


@dataclass(frozen=True, slots=True)
class InventoryResult:
    plan: ScanPlan
    started_at: datetime
    finished_at: datetime
    hosts: tuple[HostInventory, ...] = ()
    tested: int = 0
    interrupted: bool = False
    out_of_time: bool = False
    errors: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

    @property
    def untested(self) -> int:
        return max(0, self.plan.probes - self.tested)

    @property
    def responding_hosts(self) -> tuple[HostInventory, ...]:
        return tuple(host for host in self.hosts if host.responded)

    @property
    def open_count(self) -> int:
        return sum(len(host.open_ports) for host in self.hosts)

    @property
    def succeeded(self) -> bool:
        failed = sum(host.failed for host in self.hosts)
        return self.tested > failed

    @property
    def duration_seconds(self) -> float:
        return max(0.0, (self.finished_at - self.started_at).total_seconds())


def count_states(outcomes: tuple[ProbeOutcome, ...]) -> Counter[PortState]:
    return Counter(outcome.state for outcome in outcomes)

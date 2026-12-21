from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from network_mapper.domain.hardware import Hardware
from network_mapper.domain.scope import IpAddress
from network_mapper.domain.target import MapTarget


class ProbeState(Enum):
    OPEN = "open"
    REFUSED = "refused"
    SILENT = "silent"
    UNREACHABLE = "unreachable"
    ERROR = "error"

    @property
    def proves_activity(self) -> bool:
        return self in {ProbeState.OPEN, ProbeState.REFUSED}


@dataclass(frozen=True, slots=True)
class ProbeOutcome:
    state: ProbeState
    detail: str = ""


@dataclass(frozen=True, slots=True)
class ProbeRecord:
    address: str
    port: int
    outcome: ProbeOutcome


@dataclass(frozen=True, slots=True)
class MapPlan:
    target: MapTarget
    host_count: int
    ports: tuple[int, ...]
    rate: int
    workers: int
    timeout: float
    names: bool
    minimum_seconds: float
    maximum_seconds: float
    budget: float
    notes: tuple[str, ...] = ()

    @property
    def probes(self) -> int:
        return self.host_count * len(self.ports)


@dataclass(frozen=True, slots=True)
class ActiveHost:
    address: IpAddress
    open_ports: tuple[int, ...] = ()
    refused_ports: tuple[int, ...] = ()
    via_arp: bool = False
    hardware: Hardware | None = None
    name: str = ""
    this_computer: bool = False
    gateway: bool = False

    @property
    def answered_tcp(self) -> bool:
        return bool(self.open_ports or self.refused_ports)

    @property
    def only_arp(self) -> bool:
        return self.via_arp and not self.answered_tcp


@dataclass(frozen=True, slots=True)
class MapResult:
    plan: MapPlan
    started_at: datetime
    finished_at: datetime
    hosts: tuple[ActiveHost, ...] = ()
    tested: int = 0
    failed: int = 0
    interrupted: bool = False
    out_of_time: bool = False
    arp_available: bool = False
    gateways: tuple[ipaddress.IPv4Address, ...] = ()
    local_addresses: tuple[IpAddress, ...] = ()
    errors: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

    @property
    def untested(self) -> int:
        return max(0, self.plan.probes - self.tested)

    @property
    def only_arp_count(self) -> int:
        return sum(1 for host in self.hosts if host.only_arp)

    @property
    def succeeded(self) -> bool:
        return self.tested > self.failed or any(host.via_arp for host in self.hosts)

    @property
    def duration_seconds(self) -> float:
        return max(0.0, (self.finished_at - self.started_at).total_seconds())

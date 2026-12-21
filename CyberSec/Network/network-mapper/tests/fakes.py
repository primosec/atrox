from __future__ import annotations

import contextlib
import ipaddress
import socket
import threading
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from network_mapper.application.contracts import NameReport, SweepReport, SweepSettings
from network_mapper.application.service import NetworkMapService
from network_mapper.domain.environment import (
    ConnectedRoute,
    DefaultRoute,
    HostContext,
    Neighbor,
    NeighborReading,
)
from network_mapper.domain.result import ProbeOutcome, ProbeRecord, ProbeState
from network_mapper.domain.scope import IpAddress
from network_mapper.infrastructure.vendor_loader import load_vendors

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
OPEN = ProbeOutcome(ProbeState.OPEN)
REFUSED = ProbeOutcome(ProbeState.REFUSED)
SILENT = ProbeOutcome(ProbeState.SILENT)
LAN = ipaddress.IPv4Network("192.168.10.0/24")
GATEWAY = ipaddress.IPv4Address("192.168.10.1")
THIS_COMPUTER = ipaddress.IPv4Address("192.168.10.20")
CONTEXT = HostContext(
    available=True,
    connected=(
        ConnectedRoute("eth0", LAN, 100),
        ConnectedRoute("docker0", ipaddress.IPv4Network("172.17.0.0/16")),
    ),
    defaults=(DefaultRoute("eth0", GATEWAY, 100),),
    addresses=(ipaddress.IPv4Address("127.0.0.1"), THIS_COMPUTER),
)


def neighbor(address: str, mac: str) -> Neighbor:
    return Neighbor(ipaddress.ip_address(address), mac, "eth0")


class FixedClock:
    def __init__(self) -> None:
        self._current = NOW

    def now(self) -> datetime:
        value = self._current
        self._current += timedelta(seconds=1)
        return value


@dataclass
class FakeSweeper:
    outcomes: Mapping[tuple[str, int], ProbeOutcome] = field(default_factory=dict)
    default: ProbeOutcome = SILENT
    limit: int | None = None
    interrupted: bool = False
    out_of_time: bool = False
    probes: list[tuple[str, int]] = field(default_factory=list)
    settings: list[SweepSettings] = field(default_factory=list)

    def sweep(self, probes: Iterable[tuple[str, int]], settings: SweepSettings) -> SweepReport:
        self.probes = list(probes)
        self.settings.append(settings)
        records = tuple(
            ProbeRecord(address, port, self.outcomes.get((address, port), self.default))
            for address, port in self.probes[: self.limit]
        )
        return SweepReport(records, self.interrupted, self.out_of_time)


@dataclass
class FakeEnvironment:
    host_context: HostContext = CONTEXT
    reading: NeighborReading = field(default_factory=lambda: NeighborReading(True))
    source: IpAddress | None = THIS_COMPUTER
    calls: list[str] = field(default_factory=list)

    def context(self) -> HostContext:
        self.calls.append("context")
        return self.host_context

    def neighbors(self) -> NeighborReading:
        self.calls.append("neighbors")
        return self.reading

    def source_address(self, destination: IpAddress) -> IpAddress | None:
        self.calls.append(f"source {destination}")
        return self.source


@dataclass
class FakeResolver:
    names: Mapping[str, str] = field(default_factory=dict)
    unanswered: int = 0
    interrupted: bool = False
    calls: list[tuple[str, ...]] = field(default_factory=list)

    def resolve(self, addresses: Sequence[str], timeout: float) -> NameReport:
        self.calls.append(tuple(addresses))
        found = {address: self.names[address] for address in addresses if address in self.names}
        return NameReport(found, self.unanswered, self.interrupted)


def build_service(
    sweeper: FakeSweeper | None = None,
    environment: FakeEnvironment | None = None,
    resolver: FakeResolver | None = None,
) -> NetworkMapService:
    return NetworkMapService(
        sweeper or FakeSweeper(),
        environment or FakeEnvironment(),
        resolver or FakeResolver(),
        load_vendors(),
        FixedClock(),
    )


class LocalServer:
    def __init__(self, address: str = "127.0.0.1", port: int = 0) -> None:
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._socket.bind((address, port))
        self._socket.listen(64)
        self.port = int(self._socket.getsockname()[1])
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def close(self) -> None:
        with contextlib.suppress(OSError):
            self._socket.shutdown(socket.SHUT_RDWR)
        self._socket.close()
        self._thread.join(2)

    def _serve(self) -> None:
        while True:
            try:
                connection, _ = self._socket.accept()
            except OSError:
                return
            connection.close()

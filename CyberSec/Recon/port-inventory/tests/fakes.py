from __future__ import annotations

import contextlib
import socket
import threading
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from port_inventory.application.contracts import SweepReport, SweepSettings
from port_inventory.application.service import InventoryService
from port_inventory.domain.errors import ResolutionError
from port_inventory.domain.result import PortState, ProbeOutcome, ProbeRecord
from port_inventory.infrastructure.service_loader import load_services

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
OPEN = ProbeOutcome(PortState.OPEN)
CLOSED = ProbeOutcome(PortState.CLOSED)
FILTERED = ProbeOutcome(PortState.FILTERED)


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
    default: ProbeOutcome = CLOSED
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
class FakeResolver:
    addresses: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    calls: list[str] = field(default_factory=list)

    def resolve(self, hostname: str) -> tuple[str, ...]:
        self.calls.append(hostname)
        if hostname not in self.addresses:
            raise ResolutionError(f"Não foi possível resolver {hostname}")
        return self.addresses[hostname]


def build_service(sweeper: FakeSweeper | None = None, resolver: FakeResolver | None = None) -> InventoryService:
    return InventoryService(sweeper or FakeSweeper(), resolver or FakeResolver(), load_services(), FixedClock())


class LocalServer:
    def __init__(self, greeting: bytes = b"") -> None:
        self._greeting = greeting
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._socket.bind(("127.0.0.1", 0))
        self._socket.listen(16)
        self.port = int(self._socket.getsockname()[1])
        self._held: list[socket.socket] = []
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def close(self) -> None:
        with contextlib.suppress(OSError):
            self._socket.shutdown(socket.SHUT_RDWR)
        self._socket.close()
        self._thread.join(2)
        for connection in self._held:
            connection.close()

    def _serve(self) -> None:
        while True:
            try:
                connection, _ = self._socket.accept()
            except OSError:
                return
            self._held.append(connection)
            if self._greeting:
                with contextlib.suppress(OSError):
                    connection.sendall(self._greeting)

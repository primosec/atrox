from __future__ import annotations

import ipaddress
from collections import defaultdict
from collections.abc import Iterator, Sequence

from port_inventory.application.contracts import Clock, Resolver, Sweeper, SweepReport, SweepSettings
from port_inventory.application.options import InventoryOptions
from port_inventory.application.planner import build_plan
from port_inventory.domain.errors import ResolutionError
from port_inventory.domain.result import (
    HostInventory,
    InventoryResult,
    OpenPort,
    PortState,
    ProbeRecord,
    ScanPlan,
    count_states,
)
from port_inventory.domain.scope import canonical
from port_inventory.domain.services import ServiceCatalog
from port_inventory.domain.target import InventoryTarget, TargetKind, hosts_of, parse_target

MAX_ERROR_DETAILS = 5
SUSPICIOUS_OPEN_PORTS = 50
SUSPICIOUS_OPEN_RATIO = 0.9


class InventoryService:
    def __init__(self, sweeper: Sweeper, resolver: Resolver, catalog: ServiceCatalog, clock: Clock) -> None:
        self._sweeper = sweeper
        self._resolver = resolver
        self._catalog = catalog
        self._clock = clock

    def plan(self, target: InventoryTarget | str, options: InventoryOptions | None = None) -> ScanPlan:
        return build_plan(_as_target(target), options or InventoryOptions(), self._catalog)

    def inventory(self, target: InventoryTarget | str, options: InventoryOptions | None = None) -> InventoryResult:
        resolved = _as_target(target)
        chosen = options or InventoryOptions()
        plan = self.plan(resolved, chosen)
        started = self._clock.now()
        notes: list[str] = []
        if resolved.kind is TargetKind.HOSTNAME:
            try:
                address, note = self._resolve(resolved.label)
            except ResolutionError as error:
                return InventoryResult(plan, started, self._clock.now(), errors=(str(error),))
            notes.append(note)
            pinned = InventoryTarget(TargetKind.HOSTNAME, resolved.label, address=ipaddress.ip_address(address))
            plan = self.plan(pinned, chosen)
        addresses = _addresses(plan.target)
        report = self._sweeper.sweep(
            _probes(addresses, plan.ports),
            SweepSettings(plan.rate, plan.workers, plan.timeout, plan.budget, plan.banner),
        )
        hosts = self._hosts(addresses, report)
        notes.extend(_accepts_everything(hosts))
        return InventoryResult(
            plan=plan,
            started_at=started,
            finished_at=self._clock.now(),
            hosts=hosts,
            tested=len(report.records),
            interrupted=report.interrupted,
            out_of_time=report.out_of_time,
            errors=_failures(report.records),
            notes=tuple(notes),
        )

    def _resolve(self, hostname: str) -> tuple[str, str]:
        found = [canonical(ipaddress.ip_address(text)) for text in self._resolver.resolve(hostname)]
        if not found:
            raise ResolutionError(f"{hostname} não tem endereço IP no DNS")
        ordered = sorted(dict.fromkeys(found), key=lambda address: address.version)
        chosen = str(ordered[0])
        others = [str(address) for address in ordered[1:]]
        note = f"{hostname} resolvido para {chosen}"
        if others:
            note += f"; não testados: {', '.join(others)}"
        return chosen, note

    def _hosts(self, addresses: Sequence[str], report: SweepReport) -> tuple[HostInventory, ...]:
        grouped: dict[str, list[ProbeRecord]] = defaultdict(list)
        for record in report.records:
            grouped[record.address].append(record)
        return tuple(self._host(address, grouped[address]) for address in addresses if address in grouped)

    def _host(self, address: str, records: Sequence[ProbeRecord]) -> HostInventory:
        counts = count_states(tuple(record.outcome for record in records))
        opened = sorted(
            (record for record in records if record.outcome.state is PortState.OPEN), key=lambda record: record.port
        )
        return HostInventory(
            address=address,
            open_ports=tuple(
                OpenPort(record.port, self._catalog.find(record.port), record.outcome.banner) for record in opened
            ),
            closed=counts[PortState.CLOSED],
            filtered=counts[PortState.FILTERED],
            unreachable=counts[PortState.UNREACHABLE],
            failed=counts[PortState.ERROR],
        )


def _addresses(target: InventoryTarget) -> tuple[str, ...]:
    if target.network is not None:
        return tuple(str(address) for address in hosts_of(target.network))
    return (str(target.address),)


def _probes(addresses: Sequence[str], ports: Sequence[int]) -> Iterator[tuple[str, int]]:
    for port in ports:
        for address in addresses:
            yield address, port


def _accepts_everything(hosts: Sequence[HostInventory]) -> Iterator[str]:
    for host in hosts:
        opened = len(host.open_ports)
        if opened >= SUSPICIOUS_OPEN_PORTS and opened >= SUSPICIOUS_OPEN_RATIO * host.tested:
            yield (
                f"{host.address} aceitou quase todas as portas testadas: provável firewall, proxy ou honeypot que "
                "responde por todas, e não serviços reais"
            )


def _failures(records: Sequence[ProbeRecord]) -> tuple[str, ...]:
    details = dict.fromkeys(
        record.outcome.detail for record in records if record.outcome.state is PortState.ERROR and record.outcome.detail
    )
    return tuple(details)[:MAX_ERROR_DETAILS]


def _as_target(target: InventoryTarget | str) -> InventoryTarget:
    return target if isinstance(target, InventoryTarget) else parse_target(target)

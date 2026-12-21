from __future__ import annotations

from collections.abc import Iterator, Sequence

from network_mapper.application.assembly import Surroundings, assemble_hosts, failures, with_names
from network_mapper.application.contracts import (
    Clock,
    HostEnvironment,
    NameReport,
    ReverseResolver,
    Sweeper,
    SweepSettings,
)
from network_mapper.application.options import MAX_NAMES, NAMES_SECONDS, MapOptions
from network_mapper.application.planner import build_plan
from network_mapper.domain.environment import HostContext, NeighborReading
from network_mapper.domain.hardware import VendorCatalog
from network_mapper.domain.local_networks import select_local_networks
from network_mapper.domain.result import ActiveHost, MapPlan, MapResult, ProbeState
from network_mapper.domain.scope import IpAddress, is_allowed
from network_mapper.domain.target import MapTarget, hosts_of, network_of, parse_target

MAX_ERROR_DETAILS = 5
SUSPICIOUS_MINIMUM_HOSTS = 16
SUSPICIOUS_RATIO = 0.9
ARP_UNAVAILABLE = "Cache ARP indisponível (sem /proc/net/arp): só as respostas TCP contam"
IPV6_NEIGHBORS = "Em IPv6 o cache de vizinhos não está em /proc: só as respostas TCP contam"


class NetworkMapService:
    def __init__(
        self,
        sweeper: Sweeper,
        environment: HostEnvironment,
        resolver: ReverseResolver,
        vendors: VendorCatalog,
        clock: Clock,
    ) -> None:
        self._sweeper = sweeper
        self._environment = environment
        self._resolver = resolver
        self._vendors = vendors
        self._clock = clock

    def local_target(self) -> MapTarget:
        context = self._environment.context()
        primary = context.primary_default
        source = self._environment.source_address(primary.gateway) if primary is not None else None
        return select_local_networks(context, source if source is not None and is_allowed(source) else None)

    def plan(self, target: MapTarget | str, options: MapOptions | None = None) -> MapPlan:
        return build_plan(_as_target(target), options or MapOptions())

    def map(self, target: MapTarget | str, options: MapOptions | None = None) -> MapResult:
        chosen = options or MapOptions()
        plan = self.plan(target, chosen)
        started = self._clock.now()
        addresses = hosts_of(plan.target)
        report = self._sweeper.sweep(
            _probes(addresses, plan.ports), SweepSettings(plan.rate, plan.workers, plan.timeout, plan.budget)
        )
        context = self._environment.context()
        reading = self._environment.neighbors()
        surroundings = _surroundings(plan, context, reading)
        hosts = assemble_hosts(addresses, report.records, surroundings, self._vendors)
        names = self._names(hosts) if plan.names and not report.interrupted else NameReport()
        failed = sum(1 for record in report.records if record.outcome.state is ProbeState.ERROR)
        return MapResult(
            plan=plan,
            started_at=started,
            finished_at=self._clock.now(),
            hosts=with_names(hosts, names.names),
            tested=len(report.records),
            failed=failed,
            interrupted=report.interrupted or names.interrupted,
            out_of_time=report.out_of_time,
            arp_available=reading.available,
            gateways=context.gateways,
            local_addresses=context.addresses,
            errors=failures(report.records, MAX_ERROR_DETAILS),
            notes=_notes(plan, reading, hosts, names),
        )

    def _names(self, hosts: Sequence[ActiveHost]) -> NameReport:
        return self._resolver.resolve([str(host.address) for host in hosts[:MAX_NAMES]], NAMES_SECONDS)


def _surroundings(plan: MapPlan, context: HostContext, reading: NeighborReading) -> Surroundings:
    inside = tuple(
        neighbor for neighbor in reading.neighbors if network_of(neighbor.address, plan.target.networks) is not None
    )
    return Surroundings(inside, context.addresses, context.gateways)


def _probes(addresses: Sequence[IpAddress], ports: Sequence[int]) -> Iterator[tuple[str, int]]:
    for port in ports:
        for address in addresses:
            yield str(address), port


def _notes(plan: MapPlan, reading: NeighborReading, hosts: Sequence[ActiveHost], names: NameReport) -> tuple[str, ...]:
    notes: list[str] = []
    if not reading.available:
        notes.append(ARP_UNAVAILABLE)
    if any(network.version == 6 for network in plan.target.networks):
        notes.append(IPV6_NEIGHBORS)
    notes.extend(_answers_for_everyone(plan, hosts))
    if plan.names and len(hosts) > MAX_NAMES:
        notes.append(f"Nomes consultados só para os primeiros {MAX_NAMES} hosts ativos")
    if names.unanswered:
        notes.append(f"{names.unanswered} consulta(s) de nome sem resposta dentro de {NAMES_SECONDS:g} s")
    return tuple(notes)


def _answers_for_everyone(plan: MapPlan, hosts: Sequence[ActiveHost]) -> Iterator[str]:
    loopback = all(network.is_loopback for network in plan.target.networks)
    answered = sum(1 for host in hosts if host.answered_tcp)
    if loopback or plan.host_count < SUSPICIOUS_MINIMUM_HOSTS:
        return
    if answered >= SUSPICIOUS_RATIO * plan.host_count:
        yield (
            "Quase todos os endereços responderam por TCP: provável firewall ou roteador respondendo no lugar dos "
            "hosts; confirme pelo ARP ou de outro ponto da rede"
        )


def _as_target(target: MapTarget | str) -> MapTarget:
    return target if isinstance(target, MapTarget) else parse_target(target)

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TypeVar

from asn_explorer.application.options import ExplorerOptions
from asn_explorer.application.planner import ROUTING_SECTIONS, ROUTING_SOURCE, build_plan
from asn_explorer.application.ports import Clock, RegistrySource, RoutingSource
from asn_explorer.domain.asn import format_asn
from asn_explorer.domain.errors import ExplorerError
from asn_explorer.domain.registry import RegistryRecord
from asn_explorer.domain.result import ExplorationResult, PlannedQuery, Section, SectionError, SourceUsed
from asn_explorer.domain.routing import IpOrigin, NeighbourReport, PrefixReport, RoutingOverview
from asn_explorer.domain.target import ExplorationTarget, TargetKind, parse_target

T = TypeVar("T")
DIRECTORY_SOURCE = "Diretório RDAP da IANA"
REGISTRY_SOURCE = "RDAP do registro regional (RIR)"


@dataclass
class _Collector:
    errors: list[SectionError] = field(default_factory=list)
    sources: list[SourceUsed] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def run(self, section: Section, action: Callable[[], T]) -> T | None:
        try:
            return action()
        except ExplorerError as error:
            self.errors.append(SectionError(section, str(error)))
            return None

    def used(self, name: str, url: str) -> None:
        source = SourceUsed(name, url)
        if source not in self.sources:
            self.sources.append(source)


@dataclass(frozen=True, slots=True)
class _AsnSections:
    registry: RegistryRecord | None = None
    overview: RoutingOverview | None = None
    prefixes: PrefixReport | None = None
    neighbours: NeighbourReport | None = None


class ExplorerService:
    def __init__(self, registry: RegistrySource, routing: RoutingSource, clock: Clock) -> None:
        self._registry = registry
        self._routing = routing
        self._clock = clock

    def plan(self, target: ExplorationTarget | str, options: ExplorerOptions | None = None) -> tuple[PlannedQuery, ...]:
        return build_plan(_as_target(target), options or ExplorerOptions(), self._registry, self._routing)

    def explore(self, target: ExplorationTarget | str, options: ExplorerOptions | None = None) -> ExplorationResult:
        resolved = _as_target(target)
        chosen = options or ExplorerOptions()
        plan = self.plan(resolved, chosen)
        started = self._clock.now()
        collector = _Collector()
        origin: IpOrigin | None = None
        asn = resolved.asn
        if resolved.kind is TargetKind.IP:
            origin = self._origin(resolved.address, chosen, collector)
            asn = _origin_asn(resolved.address, origin, collector)
        sections = self._explore_asn(asn, chosen, collector) if asn is not None else _AsnSections()
        return ExplorationResult(
            resolved,
            started,
            self._clock.now(),
            plan,
            asn=asn,
            origin=origin,
            registry=sections.registry,
            overview=sections.overview,
            prefixes=sections.prefixes,
            neighbours=sections.neighbours,
            skipped=() if chosen.include_routing else ROUTING_SECTIONS,
            errors=tuple(collector.errors),
            notes=tuple(collector.notes),
            sources=tuple(collector.sources),
        )

    def _origin(self, address: str, options: ExplorerOptions, collector: _Collector) -> IpOrigin | None:
        collector.used(ROUTING_SOURCE, self._routing.url_for(Section.ORIGIN, address))
        return collector.run(Section.ORIGIN, lambda: self._routing.origin(address, timeout=options.timeout))

    def _explore_asn(self, asn: int, options: ExplorerOptions, collector: _Collector) -> _AsnSections:
        timeout = options.timeout
        collector.used(DIRECTORY_SOURCE, self._registry.directory_url)
        registry = collector.run(Section.REGISTRY, lambda: self._registry.autnum(asn, timeout=timeout))
        if registry is not None:
            collector.used(REGISTRY_SOURCE, registry.rdap_url)
        if not options.include_routing:
            return _AsnSections(registry=registry)
        for section in ROUTING_SECTIONS:
            collector.used(ROUTING_SOURCE, self._routing.url_for(section, str(asn)))
        overview = collector.run(Section.OVERVIEW, lambda: self._routing.overview(asn, timeout=timeout))
        prefixes = collector.run(Section.PREFIXES, lambda: self._routing.announced_prefixes(asn, timeout=timeout))
        if prefixes is not None and prefixes.lagging:
            collector.notes.append(lag_note(prefixes))
        return _AsnSections(
            registry=registry,
            overview=overview,
            prefixes=prefixes,
            neighbours=collector.run(Section.NEIGHBOURS, lambda: self._routing.neighbours(asn, timeout=timeout)),
        )


def lag_note(prefixes: PrefixReport) -> str:
    return (
        f"Os dados do RIPEstat vão só até {prefixes.data_end}, antes do fim do período ({prefixes.window_end}): "
        "a fonte está atrasada, então ativos e retirados são medidos até essa data e "
        '"Anunciado no BGP" pode estar desatualizado'
    )


def _origin_asn(address: str, origin: IpOrigin | None, collector: _Collector) -> int | None:
    if origin is None:
        return None
    if not origin.asns:
        collector.notes.append(f"{address} não aparece anunciado no BGP: nenhum ASN de origem para explorar")
        return None
    chosen = origin.asns[0]
    if len(origin.asns) > 1:
        others = ", ".join(format_asn(number) for number in origin.asns[1:])
        collector.notes.append(
            f"Prefixo com mais de um ASN de origem (MOAS); explorado {format_asn(chosen)}, também: {others}"
        )
    return chosen


def _as_target(target: ExplorationTarget | str) -> ExplorationTarget:
    return target if isinstance(target, ExplorationTarget) else parse_target(target)

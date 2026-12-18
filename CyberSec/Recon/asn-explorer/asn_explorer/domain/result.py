from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from asn_explorer.domain.registry import RegistryRecord
from asn_explorer.domain.routing import IpOrigin, NeighbourReport, PrefixReport, RoutingOverview
from asn_explorer.domain.target import ExplorationTarget

THIRD_PARTY_TRAFFIC = "passiva, terceiros; o alvo não é contatado"


class Section(Enum):
    ORIGIN = "origin"
    REGISTRY = "registry"
    OVERVIEW = "overview"
    PREFIXES = "prefixes"
    NEIGHBOURS = "neighbours"

    @property
    def label(self) -> str:
        return {
            Section.ORIGIN: "Origem do IP",
            Section.REGISTRY: "Registro (RDAP)",
            Section.OVERVIEW: "Anúncio no BGP",
            Section.PREFIXES: "Prefixos anunciados",
            Section.NEIGHBOURS: "Vizinhos BGP",
        }[self]


@dataclass(frozen=True, slots=True)
class PlannedQuery:
    section: Section
    source: str
    destination: str
    description: str
    traffic: str = THIRD_PARTY_TRAFFIC


@dataclass(frozen=True, slots=True)
class SectionError:
    section: Section
    message: str

    @property
    def describe(self) -> str:
        return f"{self.section.label}: {self.message}"


@dataclass(frozen=True, slots=True)
class SourceUsed:
    name: str
    url: str


@dataclass(frozen=True, slots=True)
class ExplorationResult:
    target: ExplorationTarget
    started_at: datetime
    finished_at: datetime
    plan: tuple[PlannedQuery, ...]
    asn: int | None = None
    origin: IpOrigin | None = None
    registry: RegistryRecord | None = None
    overview: RoutingOverview | None = None
    prefixes: PrefixReport | None = None
    neighbours: NeighbourReport | None = None
    skipped: tuple[Section, ...] = ()
    errors: tuple[SectionError, ...] = ()
    notes: tuple[str, ...] = ()
    sources: tuple[SourceUsed, ...] = ()

    @property
    def succeeded(self) -> bool:
        return any(section is not None for section in (self.registry, self.overview, self.prefixes, self.neighbours))

    @property
    def partial(self) -> bool:
        return self.succeeded and bool(self.errors)

    @property
    def duration_seconds(self) -> float:
        return max(0.0, (self.finished_at - self.started_at).total_seconds())

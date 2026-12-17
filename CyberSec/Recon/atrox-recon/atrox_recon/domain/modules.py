from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from atrox_recon.domain.findings import Finding


class ModuleName(StrEnum):
    DOMAIN = "domain"
    DNS = "dns"
    RDAP = "rdap"
    IP = "ip"
    SUBDOMAINS = "subdomains"
    TLS = "tls"
    HTTP = "http"

    @property
    def label(self) -> str:
        return _MODULE_LABELS[self]


_MODULE_LABELS: dict[ModuleName, str] = {
    ModuleName.DOMAIN: "Inteligência de domínio",
    ModuleName.DNS: "Mapeamento DNS",
    ModuleName.RDAP: "Registro WHOIS/RDAP",
    ModuleName.IP: "Inteligência de IP e ASN",
    ModuleName.SUBDOMAINS: "Coleta de subdomínios",
    ModuleName.TLS: "Inspeção SSL/TLS",
    ModuleName.HTTP: "Análise de cabeçalhos HTTP",
}


class ModuleStatus(StrEnum):
    OK = "ok"
    PARTIAL = "partial"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"

    @property
    def label(self) -> str:
        return _STATUS_LABELS[self]


_STATUS_LABELS: dict[ModuleStatus, str] = {
    ModuleStatus.OK: "concluído",
    ModuleStatus.PARTIAL: "parcial",
    ModuleStatus.FAILED: "falhou",
    ModuleStatus.SKIPPED: "não executado",
    ModuleStatus.CANCELLED: "cancelado",
}


class TrafficClass(StrEnum):
    LOCAL = "local"
    PASSIVE = "passive"
    THIRD_PARTY = "third_party"
    ACTIVE = "active"

    @property
    def label(self) -> str:
        return _TRAFFIC_LABELS[self]


_TRAFFIC_LABELS: dict[TrafficClass, str] = {
    TrafficClass.LOCAL: "local, sem rede",
    TrafficClass.PASSIVE: "passiva, via resolvedor DNS",
    TrafficClass.THIRD_PARTY: "passiva, em serviços públicos de terceiros",
    TrafficClass.ACTIVE: "ativa, contato direto com o alvo",
}


@dataclass(frozen=True, slots=True)
class PlannedQuery:
    module: ModuleName
    traffic: TrafficClass
    destination: str
    description: str


@dataclass(frozen=True, slots=True)
class SourceRef:
    name: str
    location: str


@dataclass(frozen=True, slots=True)
class ModuleResult:
    module: ModuleName
    status: ModuleStatus
    started_at: datetime
    finished_at: datetime
    findings: tuple[Finding, ...] = ()
    errors: tuple[str, ...] = ()
    sources: tuple[SourceRef, ...] = ()
    note: str = ""

    @property
    def duration_seconds(self) -> float:
        return max(0.0, (self.finished_at - self.started_at).total_seconds())

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from atrox_recon.domain.findings import Finding, sort_findings
from atrox_recon.domain.intel import (
    DnsReport,
    DomainIntel,
    HttpReport,
    IpReport,
    RdapDomainInfo,
    SubdomainReport,
    TlsReport,
)
from atrox_recon.domain.modules import ModuleName, ModuleResult, ModuleStatus, PlannedQuery, SourceRef
from atrox_recon.domain.target import Target

_EXECUTED_STATUSES = frozenset({ModuleStatus.OK, ModuleStatus.PARTIAL, ModuleStatus.FAILED, ModuleStatus.CANCELLED})


@dataclass(frozen=True, slots=True)
class ReconResult:
    target: Target
    tool_id: str
    tool_version: str
    started_at: datetime
    finished_at: datetime
    resolver: str
    plan: tuple[PlannedQuery, ...]
    modules: tuple[ModuleResult, ...]
    domain: DomainIntel | None = None
    dns: DnsReport | None = None
    rdap: RdapDomainInfo | None = None
    ip: IpReport | None = None
    subdomains: SubdomainReport | None = None
    tls: TlsReport | None = None
    http: HttpReport | None = None
    cancelled: bool = False

    @property
    def status(self) -> ModuleStatus:
        statuses = [module.status for module in self.modules if module.status in _EXECUTED_STATUSES]
        if self.cancelled or ModuleStatus.CANCELLED in statuses:
            return ModuleStatus.CANCELLED
        if not statuses or all(status is ModuleStatus.OK for status in statuses):
            return ModuleStatus.OK
        if all(status is ModuleStatus.FAILED for status in statuses):
            return ModuleStatus.FAILED
        return ModuleStatus.PARTIAL

    @property
    def duration_seconds(self) -> float:
        return max(0.0, (self.finished_at - self.started_at).total_seconds())

    @property
    def findings(self) -> tuple[Finding, ...]:
        return sort_findings(finding for module in self.modules for finding in module.findings)

    @property
    def errors(self) -> tuple[str, ...]:
        return tuple(f"{module.module.label}: {error}" for module in self.modules for error in module.errors)

    @property
    def sources(self) -> tuple[SourceRef, ...]:
        return tuple(dict.fromkeys(source for module in self.modules for source in module.sources))

    @property
    def executed_modules(self) -> tuple[ModuleName, ...]:
        return tuple(module.module for module in self.modules if module.status in _EXECUTED_STATUSES)

    def module(self, name: ModuleName) -> ModuleResult | None:
        return next((module for module in self.modules if module.module is name), None)

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

from atrox_recon.domain.findings import Finding
from atrox_recon.domain.modules import ModuleStatus, SourceRef

DataT = TypeVar("DataT")


@dataclass(frozen=True, slots=True)
class ModuleOutcome(Generic[DataT]):
    data: DataT | None
    status: ModuleStatus
    findings: tuple[Finding, ...] = ()
    errors: tuple[str, ...] = ()
    sources: tuple[SourceRef, ...] = ()
    note: str = ""


def status_for(successes: int, failures: int) -> ModuleStatus:
    if failures == 0:
        return ModuleStatus.OK
    if successes == 0:
        return ModuleStatus.FAILED
    return ModuleStatus.PARTIAL

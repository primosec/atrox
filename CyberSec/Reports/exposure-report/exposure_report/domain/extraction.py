from __future__ import annotations

from dataclasses import dataclass

from exposure_report.domain.assets import Asset
from exposure_report.domain.findings import Finding


@dataclass(frozen=True, slots=True)
class ToolSection:
    source: int
    tool_name: str
    target: str
    status: str
    highlights: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Extraction:
    target: str
    status: str
    assets: tuple[Asset, ...]
    findings: tuple[Finding, ...]
    section: ToolSection

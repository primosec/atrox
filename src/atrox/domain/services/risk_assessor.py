from __future__ import annotations

from atrox.domain.entities import DiscoveredTool
from atrox.domain.value_objects import RiskLevel

_CATEGORY_BASELINE: dict[str, RiskLevel] = {
    "malware": RiskLevel.CRITICAL,
    "exploitation": RiskLevel.HIGH,
    "pentest": RiskLevel.MEDIUM,
    "recon": RiskLevel.MEDIUM,
    "network": RiskLevel.MEDIUM,
    "forensics": RiskLevel.LOW,
    "scripts": RiskLevel.LOW,
    "reports": RiskLevel.LOW,
}


class RiskAssessor:
    def baseline_for(self, category_slug: str | None) -> RiskLevel:
        if category_slug is None:
            return RiskLevel.UNKNOWN
        return _CATEGORY_BASELINE.get(category_slug, RiskLevel.UNKNOWN)

    def assess(self, discovered: DiscoveredTool, category_slug: str | None) -> RiskLevel:
        level = self.baseline_for(category_slug)
        if discovered.is_binary:
            level = level.at_least(RiskLevel.HIGH)
        if level is RiskLevel.UNKNOWN and discovered.language.is_runnable_candidate:
            level = RiskLevel.MEDIUM
        return level

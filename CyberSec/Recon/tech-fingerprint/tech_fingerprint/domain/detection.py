from __future__ import annotations

from dataclasses import dataclass

from tech_fingerprint.domain.signatures import Category, EvidenceSource

CONFIDENCE_HIGH = 100
CONFIDENCE_MEDIUM = 50


@dataclass(frozen=True, slots=True)
class Evidence:
    source: EvidenceSource
    key: str
    value: str

    @property
    def describe(self) -> str:
        origin = f"{self.source.label} {self.key}" if self.key else self.source.label
        return f"{origin}: {self.value}"


@dataclass(frozen=True, slots=True)
class Detection:
    name: str
    category: Category
    confidence: int
    version: str = ""
    version_source: EvidenceSource | None = None
    evidence: tuple[Evidence, ...] = ()
    implied_by: tuple[str, ...] = ()

    @property
    def label(self) -> str:
        return f"{self.name} {self.version}" if self.version else self.name

    @property
    def confidence_label(self) -> str:
        if self.confidence >= CONFIDENCE_HIGH:
            return "alta"
        if self.confidence >= CONFIDENCE_MEDIUM:
            return "média"
        return "baixa"

    @property
    def implied(self) -> bool:
        return not self.evidence

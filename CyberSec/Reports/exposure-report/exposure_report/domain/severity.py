from __future__ import annotations

from enum import Enum


class Severity(Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"

    @property
    def label(self) -> str:
        return _LABELS[self]

    @property
    def rank(self) -> int:
        return _RANKS[self]

    def at_least(self, minimum: Severity) -> bool:
        return self.rank >= minimum.rank


class SeverityBasis(Enum):
    DECLARED = "declared"
    MAPPED = "mapped"

    @property
    def label(self) -> str:
        return _BASIS_LABELS[self]


_LABELS = {
    Severity.HIGH: "alta",
    Severity.MEDIUM: "média",
    Severity.LOW: "baixa",
    Severity.INFO: "informativa",
}
_RANKS = {Severity.HIGH: 3, Severity.MEDIUM: 2, Severity.LOW: 1, Severity.INFO: 0}
_BASIS_LABELS = {
    SeverityBasis.DECLARED: "declarada pela ferramenta de origem",
    SeverityBasis.MAPPED: "mapeamento conservador do relatório",
}
_DECLARED_NAMES = {
    "high": Severity.HIGH,
    "medium": Severity.MEDIUM,
    "low": Severity.LOW,
    "info": Severity.INFO,
}

ORDERED_SEVERITIES = (Severity.HIGH, Severity.MEDIUM, Severity.LOW, Severity.INFO)


def declared_severity(name: str) -> Severity | None:
    return _DECLARED_NAMES.get(name.strip().lower())

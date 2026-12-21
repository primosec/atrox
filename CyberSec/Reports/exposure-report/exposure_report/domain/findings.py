from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from exposure_report.domain.severity import Severity, SeverityBasis
from exposure_report.domain.text import shorten

MAX_TITLE_LENGTH = 200
MAX_EVIDENCE_LENGTH = 600
MAX_RECOMMENDATION_LENGTH = 300
MAX_ASSET_LENGTH = 300


class FindingCategory(Enum):
    SERVICE = "service"
    WEB = "web"
    TLS = "tls"
    DNS = "dns"
    REGISTRATION = "registration"
    TECHNOLOGY = "technology"
    URL = "url"
    METADATA = "metadata"
    NETWORK = "network"
    OTHER = "other"

    @property
    def label(self) -> str:
        return _LABELS[self]


_LABELS = {
    FindingCategory.SERVICE: "serviço exposto",
    FindingCategory.WEB: "configuração web",
    FindingCategory.TLS: "TLS e certificado",
    FindingCategory.DNS: "DNS e e-mail",
    FindingCategory.REGISTRATION: "registro de domínio",
    FindingCategory.TECHNOLOGY: "tecnologia e versão",
    FindingCategory.URL: "URL de interesse",
    FindingCategory.METADATA: "metadados de documento",
    FindingCategory.NETWORK: "rede local",
    FindingCategory.OTHER: "outros",
}


@dataclass(frozen=True, slots=True)
class Finding:
    severity: Severity
    basis: SeverityBasis
    category: FindingCategory
    asset: str
    title: str
    evidence: str
    recommendation: str
    sources: tuple[int, ...]

    @classmethod
    def of(
        cls,
        severity: Severity,
        basis: SeverityBasis,
        category: FindingCategory,
        *,
        asset: str,
        title: str,
        evidence: str,
        recommendation: str,
        source: int,
    ) -> Finding:
        return cls(
            severity=severity,
            basis=basis,
            category=category,
            asset=shorten(asset.strip(), MAX_ASSET_LENGTH),
            title=shorten(title.strip(), MAX_TITLE_LENGTH),
            evidence=shorten(evidence.strip(), MAX_EVIDENCE_LENGTH),
            recommendation=shorten(recommendation.strip(), MAX_RECOMMENDATION_LENGTH),
            sources=(source,),
        )

    @property
    def key(self) -> tuple[str, str, str, str]:
        return self.category.value, self.asset.lower(), self.title, self.evidence

    def sort_key(self) -> tuple[int, str, str, str]:
        return -self.severity.rank, self.category.value, self.asset.lower(), self.title

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from tech_fingerprint.domain.detection import Detection, Evidence
from tech_fingerprint.domain.page import Page
from tech_fingerprint.domain.target import WebTarget

ACTIVE_TRAFFIC = "ativa, contato direto com o alvo"


@dataclass(frozen=True, slots=True)
class PlannedRequest:
    method: str
    destination: str
    description: str
    traffic: str = ACTIVE_TRAFFIC


@dataclass(frozen=True, slots=True)
class FingerprintResult:
    target: WebTarget
    started_at: datetime
    finished_at: datetime
    plan: tuple[PlannedRequest, ...]
    verify_tls: bool
    page: Page | None = None
    detections: tuple[Detection, ...] = ()
    declarations: tuple[Evidence, ...] = ()
    errors: tuple[str, ...] = ()

    @property
    def succeeded(self) -> bool:
        return self.page is not None

    @property
    def duration_seconds(self) -> float:
        return max(0.0, (self.finished_at - self.started_at).total_seconds())

    @property
    def exposed_versions(self) -> tuple[Detection, ...]:
        return tuple(detection for detection in self.detections if detection.version)

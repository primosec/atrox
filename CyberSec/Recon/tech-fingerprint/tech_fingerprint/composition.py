from __future__ import annotations

from pathlib import Path

from tech_fingerprint.application.service import FingerprintService
from tech_fingerprint.infrastructure.clock import SystemClock
from tech_fingerprint.infrastructure.http_fetcher import HttpPageFetcher
from tech_fingerprint.infrastructure.signature_loader import SIGNATURES_FILE, load_technologies


def create_fingerprint_service(signatures: Path = SIGNATURES_FILE) -> FingerprintService:
    return FingerprintService(HttpPageFetcher(), load_technologies(signatures), SystemClock())

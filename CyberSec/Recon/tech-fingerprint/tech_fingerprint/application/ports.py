from __future__ import annotations

from datetime import datetime
from typing import Protocol

from tech_fingerprint.application.options import FingerprintOptions
from tech_fingerprint.domain.page import Page
from tech_fingerprint.domain.target import WebTarget


class PageFetcher(Protocol):
    def fetch(self, target: WebTarget, options: FingerprintOptions) -> Page: ...


class Clock(Protocol):
    def now(self) -> datetime: ...

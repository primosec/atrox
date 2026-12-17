from __future__ import annotations

from datetime import datetime
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime: ...


class CancellationToken(Protocol):
    @property
    def cancelled(self) -> bool: ...

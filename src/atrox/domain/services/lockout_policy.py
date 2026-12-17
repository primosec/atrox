from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from atrox.domain.entities import LockoutState


@dataclass(frozen=True, slots=True)
class LockoutPolicy:
    free_attempts: int = 5
    base_delay_seconds: int = 30
    max_delay_seconds: int = 900

    def remaining_seconds(self, state: LockoutState, now: datetime) -> int:
        if state.locked_until is None or state.locked_until <= now:
            return 0
        return math.ceil((state.locked_until - now).total_seconds())

    def register_failure(self, state: LockoutState, now: datetime) -> LockoutState:
        attempts = state.failed_attempts + 1
        if attempts < self.free_attempts:
            return LockoutState(failed_attempts=attempts, locked_until=None)
        exponent = attempts - self.free_attempts
        delay = min(self.base_delay_seconds * (2**exponent), self.max_delay_seconds)
        return LockoutState(failed_attempts=attempts, locked_until=now + timedelta(seconds=delay))

    def reset(self) -> LockoutState:
        return LockoutState()

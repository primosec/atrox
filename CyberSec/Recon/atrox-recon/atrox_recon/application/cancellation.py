from __future__ import annotations

import threading
import time
from collections.abc import Callable

from atrox_recon.domain.errors import OperationCancelledError

MINIMUM_TIMEOUT_SECONDS = 0.1
CANCELLED_BY_USER = "Análise cancelada pelo usuário"
BUDGET_EXHAUSTED = "Tempo total da análise esgotado"


class CancellationToken:
    def __init__(self, budget_seconds: float | None = None, monotonic: Callable[[], float] = time.monotonic) -> None:
        self._event = threading.Event()
        self._monotonic = monotonic
        self._deadline = None if budget_seconds is None else monotonic() + budget_seconds

    def cancel(self) -> None:
        self._event.set()

    @property
    def cancelled_by_request(self) -> bool:
        return self._event.is_set()

    @property
    def budget_exhausted(self) -> bool:
        return self._deadline is not None and self._monotonic() >= self._deadline

    @property
    def stopped(self) -> bool:
        return self.cancelled_by_request or self.budget_exhausted

    def raise_if_stopped(self) -> None:
        if self.cancelled_by_request:
            raise OperationCancelledError(CANCELLED_BY_USER)
        if self.budget_exhausted:
            raise OperationCancelledError(BUDGET_EXHAUSTED)

    def timeout(self, preferred: float) -> float:
        self.raise_if_stopped()
        if self._deadline is None:
            return preferred
        return max(MINIMUM_TIMEOUT_SECONDS, min(preferred, self._deadline - self._monotonic()))

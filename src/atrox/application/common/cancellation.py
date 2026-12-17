from __future__ import annotations

import threading


class CancellationSource:
    def __init__(self) -> None:
        self._event = threading.Event()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def cancel(self) -> None:
        self._event.set()


class PausableCancellationSource(CancellationSource):
    def __init__(self) -> None:
        super().__init__()
        self._running = threading.Event()
        self._running.set()

    @property
    def paused(self) -> bool:
        return not self._running.is_set()

    def pause(self) -> None:
        self._running.clear()

    def resume(self) -> None:
        self._running.set()

    def cancel(self) -> None:
        super().cancel()
        self._running.set()

    def wait_if_paused(self, timeout: float | None = None) -> bool:
        return self._running.wait(timeout)

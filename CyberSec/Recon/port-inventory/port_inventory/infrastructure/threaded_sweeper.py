from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterable, Iterator

from port_inventory.application.contracts import Prober, SweepReport, SweepSettings
from port_inventory.domain.result import ProbeRecord

JOIN_INTERVAL = 0.2


class Pacer:
    def __init__(self, rate: int, stop: threading.Event, monotonic: Callable[[], float] = time.monotonic) -> None:
        self._interval = 1.0 / rate
        self._stop = stop
        self._monotonic = monotonic
        self._lock = threading.Lock()
        self._next_slot = monotonic()

    def wait(self) -> bool:
        with self._lock:
            now = self._monotonic()
            slot = max(now, self._next_slot)
            self._next_slot = slot + self._interval
        delay = slot - now
        if delay > 0:
            return not self._stop.wait(delay)
        return not self._stop.is_set()


class ThreadedSweeper:
    def __init__(self, prober: Prober, monotonic: Callable[[], float] = time.monotonic) -> None:
        self._prober = prober
        self._monotonic = monotonic

    def sweep(self, probes: Iterable[tuple[str, int]], settings: SweepSettings) -> SweepReport:
        run = _SweepRun(self._prober, iter(probes), settings, self._monotonic)
        return run.execute()


class _SweepRun:
    def __init__(
        self,
        prober: Prober,
        probes: Iterator[tuple[str, int]],
        settings: SweepSettings,
        monotonic: Callable[[], float],
    ) -> None:
        self._prober = prober
        self._probes = probes
        self._settings = settings
        self._monotonic = monotonic
        self._deadline = monotonic() + settings.budget
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._records: list[ProbeRecord] = []
        self._failures: list[BaseException] = []
        self._out_of_time = False
        self._pacer = Pacer(settings.rate, self._stop, monotonic)

    def execute(self) -> SweepReport:
        workers = [threading.Thread(target=self._work, daemon=True) for _ in range(self._settings.workers)]
        interrupted = False
        try:
            for worker in workers:
                worker.start()
            self._wait(workers)
        except KeyboardInterrupt:
            interrupted = True
            self._stop.set()
            self._wait([worker for worker in workers if worker.ident is not None])
        if self._failures:
            raise self._failures[0]
        return SweepReport(tuple(self._records), interrupted, self._out_of_time)

    def _wait(self, workers: list[threading.Thread]) -> None:
        for worker in workers:
            while worker.is_alive():
                worker.join(JOIN_INTERVAL)

    def _work(self) -> None:
        try:
            while self._step():
                pass
        except BaseException as error:
            self._failures.append(error)
            self._stop.set()

    def _step(self) -> bool:
        with self._lock:
            probe = next(self._probes, None)
        if probe is None or not self._pacer.wait():
            return False
        if self._monotonic() >= self._deadline:
            self._out_of_time = True
            self._stop.set()
            return False
        address, port = probe
        outcome = self._prober.probe(address, port, timeout=self._settings.timeout, banner=self._settings.banner)
        with self._lock:
            self._records.append(ProbeRecord(address, port, outcome))
        return True

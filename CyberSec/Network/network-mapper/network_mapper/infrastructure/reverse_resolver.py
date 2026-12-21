from __future__ import annotations

import socket
import threading
import time
from collections.abc import Callable, Iterator, Sequence

from network_mapper.application.contracts import NameReport
from network_mapper.domain.text import printable

MAX_NAME_LENGTH = 253
WORKERS = 8
WAIT_INTERVAL = 0.1
Lookup = Callable[[str], str]


def system_lookup(address: str) -> str:
    try:
        name = socket.gethostbyaddr(address)[0]
    except (OSError, UnicodeError):
        return ""
    cleaned = printable(name.rstrip("."), MAX_NAME_LENGTH)
    return "" if cleaned == address else cleaned


class SystemReverseResolver:
    def __init__(self, lookup: Lookup = system_lookup, monotonic: Callable[[], float] = time.monotonic) -> None:
        self._lookup = lookup
        self._monotonic = monotonic

    def resolve(self, addresses: Sequence[str], timeout: float) -> NameReport:
        if not addresses:
            return NameReport()
        run = _LookupRun(self._lookup, iter(addresses))
        workers = [threading.Thread(target=run.work, daemon=True) for _ in range(min(WORKERS, len(addresses)))]
        deadline = self._monotonic() + timeout
        interrupted = False
        try:
            for worker in workers:
                worker.start()
            while any(worker.is_alive() for worker in workers) and self._monotonic() < deadline:
                time.sleep(WAIT_INTERVAL)
        except KeyboardInterrupt:
            interrupted = True
        names, answered = run.snapshot()
        return NameReport(names, len(addresses) - answered, interrupted)


class _LookupRun:
    def __init__(self, lookup: Lookup, addresses: Iterator[str]) -> None:
        self._lookup = lookup
        self._addresses = addresses
        self._lock = threading.Lock()
        self._names: dict[str, str] = {}
        self._answered = 0

    def work(self) -> None:
        while True:
            with self._lock:
                address = next(self._addresses, None)
            if address is None:
                return
            name = self._lookup(address)
            with self._lock:
                self._answered += 1
                if name:
                    self._names[address] = name

    def snapshot(self) -> tuple[dict[str, str], int]:
        with self._lock:
            return dict(self._names), self._answered

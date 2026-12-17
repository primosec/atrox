from __future__ import annotations

import threading
from collections.abc import Callable
from typing import TypeVar

from atrox.application.common import CancellationSource

ResultT = TypeVar("ResultT")

POLL_INTERVAL_SECONDS = 0.1


def run_interruptible(
    task: Callable[[], ResultT],
    cancel: CancellationSource,
    on_interrupt: Callable[[], None],
) -> ResultT:
    results: list[ResultT] = []
    errors: list[BaseException] = []

    def target() -> None:
        try:
            results.append(task())
        except BaseException as error:
            errors.append(error)

    worker = threading.Thread(target=target, name="atrox-cli-task", daemon=True)
    worker.start()
    _wait(worker, cancel, on_interrupt)
    if errors:
        raise errors[0]
    if not results:
        raise RuntimeError("Tarefa em segundo plano encerrada sem resultado")
    return results[0]


def _wait(worker: threading.Thread, cancel: CancellationSource, on_interrupt: Callable[[], None]) -> None:
    while worker.is_alive():
        try:
            worker.join(POLL_INTERVAL_SECONDS)
        except KeyboardInterrupt:
            if not cancel.cancelled:
                cancel.cancel()
                on_interrupt()

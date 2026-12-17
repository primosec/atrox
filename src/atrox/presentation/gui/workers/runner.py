from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from itertools import count
from typing import TypeVar, cast

from PySide6.QtCore import QObject, QThreadPool, Signal, Slot
from shiboken6 import isValid

from atrox.presentation.gui.workers.task import ProgressReporter, Task, TaskSignals

T = TypeVar("T")
ErrorHandler = Callable[[BaseException], None]
ResultHandler = Callable[[object], None]
ProgressHandler = Callable[[object], None]


def _ignore(_: object) -> None:
    return None


def _owner_of(callback: object) -> QObject | None:
    receiver = getattr(callback, "__self__", None)
    return receiver if isinstance(receiver, QObject) else None


def _as_error(error: object) -> BaseException:
    return error if isinstance(error, BaseException) else RuntimeError(str(error))


class TaskHandle(QObject):
    completed = Signal()

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self._running = True

    @property
    def running(self) -> bool:
        return self._running

    def finish(self) -> None:
        self._running = False
        self.completed.emit()
        self.deleteLater()


@dataclass(frozen=True)
class _PendingTask:
    handle: TaskHandle
    on_success: ResultHandler
    on_error: ErrorHandler
    on_progress: ProgressHandler

    @property
    def deliverable(self) -> bool:
        return isValid(self.handle)


class TaskRunner(QObject):
    def __init__(
        self,
        error_handler: ErrorHandler,
        pool: QThreadPool | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._error_handler = error_handler
        self._pool = pool or QThreadPool.globalInstance()
        self._identifiers = count(1)
        self._pending: dict[int, _PendingTask] = {}
        self._signals = TaskSignals(self)
        self._signals.finished.connect(self._deliver_success)
        self._signals.failed.connect(self._deliver_failure)
        self._signals.progress.connect(self._deliver_progress)

    @property
    def active_count(self) -> int:
        return len(self._pending)

    def run(
        self,
        job: Callable[[], T],
        on_success: Callable[[T], None] | None = None,
        on_error: ErrorHandler | None = None,
        *,
        owner: QObject | None = None,
    ) -> TaskHandle:
        def without_progress(_: ProgressReporter) -> T:
            return job()

        return self.run_with_progress(without_progress, on_success=on_success, on_error=on_error, owner=owner)

    def run_with_progress(
        self,
        job: Callable[[ProgressReporter], T],
        *,
        on_progress: ProgressHandler | None = None,
        on_success: Callable[[T], None] | None = None,
        on_error: ErrorHandler | None = None,
        owner: QObject | None = None,
    ) -> TaskHandle:
        success = on_success or _ignore

        def deliver(result: object) -> None:
            success(cast("T", result))

        task_id = next(self._identifiers)
        handle = TaskHandle(owner or _owner_of(on_success) or self)
        self._pending[task_id] = _PendingTask(
            handle=handle,
            on_success=deliver,
            on_error=on_error or self._error_handler,
            on_progress=on_progress or _ignore,
        )
        self._pool.start(Task(task_id, job, self._signals))
        return handle

    def wait_for_done(self, timeout_ms: int = -1) -> bool:
        return self._pool.waitForDone(timeout_ms)

    @Slot(int, object)
    def _deliver_success(self, task_id: int, result: object) -> None:
        pending = self._pending.pop(task_id, None)
        if pending is None or not pending.deliverable:
            return
        try:
            pending.on_success(result)
        finally:
            _finish(pending.handle)

    @Slot(int, object)
    def _deliver_failure(self, task_id: int, error: object) -> None:
        pending = self._pending.pop(task_id, None)
        if pending is None or not pending.deliverable:
            return
        try:
            pending.on_error(_as_error(error))
        finally:
            _finish(pending.handle)

    @Slot(int, object)
    def _deliver_progress(self, task_id: int, payload: object) -> None:
        pending = self._pending.get(task_id)
        if pending is not None and pending.deliverable:
            pending.on_progress(payload)


def _finish(handle: TaskHandle) -> None:
    if isValid(handle):
        handle.finish()

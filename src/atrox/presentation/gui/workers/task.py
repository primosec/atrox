from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, QRunnable, Signal

ProgressReporter = Callable[[object], None]
Job = Callable[[ProgressReporter], object]


class TaskSignals(QObject):
    finished = Signal(int, object)
    failed = Signal(int, object)
    progress = Signal(int, object)


class Task(QRunnable):
    def __init__(self, task_id: int, job: Job, signals: TaskSignals) -> None:
        super().__init__()
        self._task_id = task_id
        self._job = job
        self._signals = signals

    def run(self) -> None:
        try:
            result = self._job(self._report)
        except Exception as error:
            self._signals.failed.emit(self._task_id, error)
        else:
            self._signals.finished.emit(self._task_id, result)

    def _report(self, payload: object) -> None:
        self._signals.progress.emit(self._task_id, payload)

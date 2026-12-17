from __future__ import annotations

import threading

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, QObject

from atrox.domain.errors import DomainValidationError
from atrox.presentation.gui.workers import ProgressReporter, TaskRunner

pytestmark = pytest.mark.gui


def _settle(runner: TaskRunner) -> None:
    for _ in range(4):
        runner.wait_for_done(5_000)
        QCoreApplication.processEvents()


def test_results_and_progress_are_delivered_on_the_gui_thread() -> None:
    errors: list[BaseException] = []
    runner = TaskRunner(errors.append)
    progress: list[object] = []
    results: list[int] = []
    callback_threads: set[int] = set()

    def job(report: ProgressReporter) -> int:
        report("metade")
        return threading.get_ident()

    def on_progress(payload: object) -> None:
        callback_threads.add(threading.get_ident())
        progress.append(payload)

    def on_success(worker_thread: int) -> None:
        callback_threads.add(threading.get_ident())
        results.append(worker_thread)

    runner.run_with_progress(job, on_progress=on_progress, on_success=on_success)
    _settle(runner)

    assert progress == ["metade"]
    assert results and results[0] != threading.get_ident()
    assert callback_threads == {threading.get_ident()}
    assert errors == []
    assert runner.active_count == 0


def test_failures_are_routed_to_the_error_handler() -> None:
    errors: list[BaseException] = []
    runner = TaskRunner(errors.append)

    def failing() -> None:
        raise DomainValidationError("valor inválido")

    runner.run(failing)
    _settle(runner)

    assert len(errors) == 1
    assert str(errors[0]) == "valor inválido"


def test_callbacks_are_dropped_when_the_owner_is_destroyed() -> None:
    errors: list[BaseException] = []
    runner = TaskRunner(errors.append)
    owner = QObject()
    release = threading.Event()
    results: list[str] = []

    def job() -> str:
        release.wait(5)
        return "concluído"

    runner.run(job, on_success=results.append, owner=owner)
    owner.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    release.set()
    _settle(runner)

    assert results == []
    assert errors == []
    assert runner.active_count == 0


class _Recorder(QObject):
    def __init__(self, sink: list[str]) -> None:
        super().__init__()
        self._sink = sink

    def record(self, value: str) -> None:
        self._sink.append(value)


def test_owner_kept_alive_only_by_its_callback_is_released_safely() -> None:
    errors: list[BaseException] = []
    runner = TaskRunner(errors.append)
    results: list[str] = []

    runner.run(lambda: "entregue", on_success=_Recorder(results).record)
    _settle(runner)
    _settle(runner)

    assert results == ["entregue"]
    assert errors == []
    assert runner.active_count == 0

from __future__ import annotations

import subprocess
import time
from dataclasses import dataclass

from atrox.domain.ports import CancellationToken, Clock, CommandSpec, OutputSink, ProcessOutcome
from atrox.domain.value_objects import ExecutionStatus, OutputStream
from atrox.infrastructure.process.output_pump import OutputBudget, SerializedSink, StreamPump
from atrox.infrastructure.process.process_control import ProcessControl
from atrox.infrastructure.process.process_control_factory import create_process_control
from atrox.infrastructure.process.spawn import spawn_piped

POLL_INTERVAL_SECONDS = 0.05
PUMP_DRAIN_SECONDS = 2.0


@dataclass(frozen=True, slots=True)
class _Supervision:
    status: ExecutionStatus
    exit_code: int | None


class SubprocessRunner:
    def __init__(self, clock: Clock, control: ProcessControl | None = None) -> None:
        self._clock = clock
        self._control = control or create_process_control()

    def run(self, spec: CommandSpec, sink: OutputSink, cancel: CancellationToken) -> ProcessOutcome:
        started_at = self._clock.now()
        serialized_sink = SerializedSink(sink)
        try:
            process = spawn_piped(spec.argv, spec.working_directory, spec.environment, self._control.spawn_options())
        except (OSError, ValueError) as error:
            serialized_sink(OutputStream.STDERR, spawn_failure_message(error))
            return ProcessOutcome(ExecutionStatus.FAILED, None, started_at, self._clock.now())
        self._control.harden(process.pid)
        budget = OutputBudget(spec.max_output_bytes, serialized_sink)
        pumps = self._start_pumps(process, budget, serialized_sink)
        supervision = self._supervise(process, spec, cancel)
        self._drain(process, pumps)
        return ProcessOutcome(
            status=supervision.status,
            exit_code=supervision.exit_code,
            started_at=started_at,
            finished_at=self._clock.now(),
            output_truncated=budget.truncated,
        )

    @staticmethod
    def _start_pumps(
        process: subprocess.Popen[bytes], budget: OutputBudget, sink: SerializedSink
    ) -> tuple[StreamPump, ...]:
        if process.stdout is None or process.stderr is None:
            return ()
        pumps = (
            StreamPump(process.stdout, OutputStream.STDOUT, budget, sink),
            StreamPump(process.stderr, OutputStream.STDERR, budget, sink),
        )
        for pump in pumps:
            pump.start()
        return pumps

    def _supervise(
        self, process: subprocess.Popen[bytes], spec: CommandSpec, cancel: CancellationToken
    ) -> _Supervision:
        deadline = time.monotonic() + spec.timeout_seconds
        while True:
            try:
                exit_code = process.wait(timeout=POLL_INTERVAL_SECONDS)
            except subprocess.TimeoutExpired:
                interruption = _interruption(cancel, deadline)
                if interruption is not None:
                    self._control.terminate_tree(process)
                    return _Supervision(interruption, process.returncode)
                continue
            return _Supervision(_status_for_exit(exit_code), exit_code)

    def _drain(self, process: subprocess.Popen[bytes], pumps: tuple[StreamPump, ...]) -> None:
        if all(pump.join(PUMP_DRAIN_SECONDS) for pump in pumps):
            return
        self._control.terminate_tree(process)
        for pump in pumps:
            pump.join(PUMP_DRAIN_SECONDS)


def _interruption(cancel: CancellationToken, deadline: float) -> ExecutionStatus | None:
    if cancel.cancelled:
        return ExecutionStatus.CANCELLED
    if time.monotonic() >= deadline:
        return ExecutionStatus.TIMED_OUT
    return None


def _status_for_exit(exit_code: int) -> ExecutionStatus:
    return ExecutionStatus.SUCCEEDED if exit_code == 0 else ExecutionStatus.FAILED


def spawn_failure_message(error: Exception) -> str:
    reason = error.strerror if isinstance(error, OSError) and error.strerror else str(error)
    return f"[ATROX] Não foi possível iniciar o processo: {reason}\n"

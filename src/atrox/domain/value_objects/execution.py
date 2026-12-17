from __future__ import annotations

from enum import StrEnum


class IsolationLevel(StrEnum):
    NONE = "none"
    HOST = "host"
    CONTAINER = "container"
    VM = "vm"
    DISPOSABLE_VM = "disposable_vm"

    @property
    def label(self) -> str:
        return _ISOLATION_LABELS[self]


class ExecutionStatus(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"
    REJECTED = "rejected"

    @property
    def is_terminal(self) -> bool:
        return self is not ExecutionStatus.RUNNING


class OutputStream(StrEnum):
    STDOUT = "stdout"
    STDERR = "stderr"


_ISOLATION_LABELS: dict[IsolationLevel, str] = {
    IsolationLevel.NONE: "Somente inspeção",
    IsolationLevel.HOST: "Host",
    IsolationLevel.CONTAINER: "Container",
    IsolationLevel.VM: "Máquina virtual",
    IsolationLevel.DISPOSABLE_VM: "Máquina virtual descartável",
}

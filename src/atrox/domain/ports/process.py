from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from atrox.domain.ports.system import CancellationToken
from atrox.domain.value_objects import ExecutionStatus, Language, OutputStream


@dataclass(frozen=True, slots=True)
class CommandSpec:
    executable: Path
    arguments: tuple[str, ...]
    working_directory: Path
    environment: Mapping[str, str]
    timeout_seconds: int
    max_output_bytes: int

    @property
    def argv(self) -> tuple[str, ...]:
        return (str(self.executable), *self.arguments)


@dataclass(frozen=True, slots=True)
class ProcessOutcome:
    status: ExecutionStatus
    exit_code: int | None
    started_at: datetime
    finished_at: datetime
    output_truncated: bool = False


@dataclass(frozen=True, slots=True)
class LaunchTarget:
    executable: Path
    prefix_arguments: tuple[str, ...] = ()

    @property
    def interpreter_name(self) -> str:
        return self.executable.stem.lower()


class OutputSink(Protocol):
    def __call__(self, stream: OutputStream, chunk: str) -> None: ...


class ProcessRunner(Protocol):
    def run(self, spec: CommandSpec, sink: OutputSink, cancel: CancellationToken) -> ProcessOutcome: ...


class LaunchResolver(Protocol):
    def resolve(self, language: Language, entrypoint: Path, tool_root: Path | None = None) -> LaunchTarget | None: ...

    def available_interpreters(self) -> Mapping[str, Path]: ...


class EnvironmentProvider(Protocol):
    def minimal_environment(self) -> Mapping[str, str]: ...


class PrivilegeInspector(Protocol):
    def is_elevated(self) -> bool: ...

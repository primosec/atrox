from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import timedelta
from pathlib import Path

from atrox.domain.ports import CancellationToken, Clock, CommandSpec, LaunchTarget, OutputSink, ProcessOutcome
from atrox.domain.value_objects import ExecutionStatus, Language, OutputStream

DEFAULT_INTERPRETERS: Mapping[Language, LaunchTarget] = {
    Language.PYTHON: LaunchTarget(Path("/usr/bin/python3"), ("-I",)),
    Language.SHELL: LaunchTarget(Path("/usr/bin/bash")),
    Language.JAVASCRIPT: LaunchTarget(Path("/usr/bin/node")),
    Language.RUBY: LaunchTarget(Path("/usr/bin/ruby")),
}

DEFAULT_ENVIRONMENT: Mapping[str, str] = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}


class FakeProcessRunner:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self.status = ExecutionStatus.SUCCEEDED
        self.exit_code: int | None = 0
        self.output: list[tuple[OutputStream, str]] = []
        self.duration = timedelta(seconds=2)
        self.output_truncated = False
        self.error: Exception | None = None
        self.before_run: Callable[[CommandSpec], None] | None = None
        self.specs: list[CommandSpec] = []

    def run(self, spec: CommandSpec, sink: OutputSink, cancel: CancellationToken) -> ProcessOutcome:
        self.specs.append(spec)
        if self.before_run is not None:
            self.before_run(spec)
        if self.error is not None:
            raise self.error
        started_at = self._clock.now()
        for stream, chunk in self.output:
            sink(stream, chunk)
        return ProcessOutcome(
            status=self.status,
            exit_code=self.exit_code,
            started_at=started_at,
            finished_at=started_at + self.duration,
            output_truncated=self.output_truncated,
        )


class FakeLaunchResolver:
    def __init__(self, targets: Mapping[Language, LaunchTarget] = DEFAULT_INTERPRETERS) -> None:
        self.targets: dict[Language, LaunchTarget] = dict(targets)
        self.native_languages: set[Language] = {Language.BINARY}
        self.calls: list[tuple[Language, Path]] = []

    def resolve(self, language: Language, entrypoint: Path, tool_root: Path | None = None) -> LaunchTarget | None:
        self.calls.append((language, entrypoint))
        if language in self.native_languages:
            return LaunchTarget(entrypoint)
        return self.targets.get(language)

    def available_interpreters(self) -> Mapping[str, Path]:
        return {target.interpreter_name: target.executable for target in self.targets.values()}


class FakeEnvironmentProvider:
    def __init__(self, environment: Mapping[str, str] = DEFAULT_ENVIRONMENT) -> None:
        self.environment = dict(environment)

    def minimal_environment(self) -> Mapping[str, str]:
        return dict(self.environment)


class FakePrivilegeInspector:
    def __init__(self, *, elevated: bool = False) -> None:
        self.elevated = elevated

    def is_elevated(self) -> bool:
        return self.elevated


class RecordingSink:
    def __init__(self) -> None:
        self.chunks: list[tuple[OutputStream, str]] = []

    def __call__(self, stream: OutputStream, chunk: str) -> None:
        self.chunks.append((stream, chunk))

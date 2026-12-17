from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

import pytest

from atrox.domain.ports import CommandSpec
from atrox.domain.value_objects import ExecutionStatus, Language, OutputStream
from atrox.infrastructure.process.environment import MinimalEnvironmentProvider
from atrox.infrastructure.process.launch_resolver import SystemLaunchResolver
from atrox.infrastructure.process.subprocess_runner import SubprocessRunner
from tests.fakes import FixedClock

pytestmark = pytest.mark.security

SENTINEL_VALUE = "sentinel-value-that-must-not-leak"


class CancelToken:
    cancelled = False


class OutputCollector:
    def __init__(self) -> None:
        self.chunks: list[tuple[OutputStream, str]] = []
        self._lock = threading.Lock()

    def __call__(self, stream: OutputStream, chunk: str) -> None:
        with self._lock:
            self.chunks.append((stream, chunk))

    def stdout(self) -> str:
        return "".join(chunk for stream, chunk in self.chunks if stream is OutputStream.STDOUT)


def _run_python(code: str, working_directory: Path, *arguments: str) -> OutputCollector:
    collector = OutputCollector()
    spec = CommandSpec(
        executable=Path(sys.executable),
        arguments=("-c", code, *arguments),
        working_directory=working_directory,
        environment=MinimalEnvironmentProvider().minimal_environment(),
        timeout_seconds=30,
        max_output_bytes=1_048_576,
    )
    outcome = SubprocessRunner(FixedClock()).run(spec, collector, CancelToken())
    assert outcome.status is ExecutionStatus.SUCCEEDED
    return collector


@pytest.mark.parametrize(
    "payload",
    [
        "; touch {marker}",
        "$(touch {marker})",
        "`touch {marker}`",
        "&& touch {marker}",
        "| touch {marker}",
        "> {marker}",
        "%COMSPEC% /c type nul > {marker}",
        "' \" ; touch {marker} #",
    ],
)
def test_shell_metacharacters_are_passed_literally(tmp_path: Path, payload: str) -> None:
    marker = tmp_path / "pwned"
    argument = payload.format(marker=marker)

    collector = _run_python("import sys; print(sys.argv[1])", tmp_path, argument)

    assert collector.stdout() == f"{argument}\n"
    assert not marker.exists()


def test_parent_environment_is_not_inherited(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ATROX_SENTINEL_SECRET", SENTINEL_VALUE)
    monkeypatch.setenv("SERVICE_API_TOKEN", SENTINEL_VALUE)
    monkeypatch.setenv("UNLISTED_VARIABLE", SENTINEL_VALUE)

    collector = _run_python("import os; print(sorted(os.environ.items()))", tmp_path)

    assert SENTINEL_VALUE not in collector.stdout()
    assert "ATROX_SENTINEL_SECRET" not in collector.stdout()


def test_child_receives_utf8_io_encoding(tmp_path: Path) -> None:
    collector = _run_python("import os; print(os.environ['PYTHONIOENCODING'])", tmp_path)

    assert collector.stdout() == "utf-8\n"


@pytest.mark.skipif(os.name != "posix", reason="usa executáveis POSIX falsos")
def test_interpreter_planted_in_tool_directory_is_never_selected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool_dir = tmp_path / "tool"
    tool_dir.mkdir()
    planted = tool_dir / "python3"
    planted.write_text("#!/bin/sh\nexit 0\n")
    planted.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tool_dir}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.chdir(tool_dir)

    target = SystemLaunchResolver().resolve(Language.PYTHON, tool_dir / "main.py")

    assert target is None or tool_dir not in target.executable.resolve().parents

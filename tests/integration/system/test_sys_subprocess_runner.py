from __future__ import annotations

import os
import sys
import threading
import time
from collections.abc import Mapping
from pathlib import Path

import pytest

from atrox.domain.ports import CommandSpec
from atrox.domain.value_objects import ExecutionStatus, OutputStream
from atrox.infrastructure.process.environment import MinimalEnvironmentProvider
from atrox.infrastructure.process.output_pump import truncation_notice
from atrox.infrastructure.process.posix_process_control import PosixProcessControl
from atrox.infrastructure.process.process_control_factory import create_process_control
from atrox.infrastructure.process.subprocess_runner import SubprocessRunner
from atrox.infrastructure.process.windows_process_control import (
    CREATE_NEW_PROCESS_GROUP,
    CREATE_NO_WINDOW,
    WindowsProcessControl,
    taskkill_path,
)
from tests.fakes import FixedClock

pytestmark = pytest.mark.integration

POSIX_ONLY = pytest.mark.skipif(os.name != "posix", reason="requer grupos de processos POSIX")


class CancelToken:
    def __init__(self) -> None:
        self.cancelled = False


class OutputCollector:
    def __init__(self) -> None:
        self.chunks: list[tuple[OutputStream, str]] = []
        self._lock = threading.Lock()

    def __call__(self, stream: OutputStream, chunk: str) -> None:
        with self._lock:
            self.chunks.append((stream, chunk))

    def text(self, stream: OutputStream) -> str:
        return "".join(chunk for chunk_stream, chunk in self.chunks if chunk_stream is stream)


def _environment() -> Mapping[str, str]:
    return MinimalEnvironmentProvider().minimal_environment()


def _python_spec(
    code: str,
    working_directory: Path,
    *arguments: str,
    timeout_seconds: int = 30,
    max_output_bytes: int = 1_048_576,
) -> CommandSpec:
    return CommandSpec(
        executable=Path(sys.executable),
        arguments=("-c", code, *arguments),
        working_directory=working_directory,
        environment=_environment(),
        timeout_seconds=timeout_seconds,
        max_output_bytes=max_output_bytes,
    )


def _runner() -> SubprocessRunner:
    control = PosixProcessControl(grace_seconds=0.5) if os.name == "posix" else WindowsProcessControl(0.5)
    return SubprocessRunner(FixedClock(), control)


def _cancel_later(token: CancelToken, delay: float) -> threading.Timer:
    timer = threading.Timer(delay, lambda: setattr(token, "cancelled", True))
    timer.start()
    return timer


def _is_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    if not Path("/proc/self/stat").exists():
        return True
    try:
        status = Path(f"/proc/{pid}/stat").read_text()
    except OSError:
        return False
    return status.split(") ", 1)[1][0] != "Z"


def _wait_until_dead(pid: int, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not _is_alive(pid):
            return True
        time.sleep(0.05)
    return False


def _wait_for_file(path: Path, timeout: float = 10.0) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.exists() and path.read_text().strip():
            return path.read_text().strip()
        time.sleep(0.05)
    raise AssertionError(f"arquivo não criado: {path}")


def test_successful_process(tmp_path: Path) -> None:
    collector = OutputCollector()

    outcome = _runner().run(_python_spec("print('olá')", tmp_path), collector, CancelToken())

    assert outcome.status is ExecutionStatus.SUCCEEDED
    assert outcome.exit_code == 0
    assert outcome.output_truncated is False
    assert collector.text(OutputStream.STDOUT) == "olá\n"


def test_non_zero_exit_is_failure(tmp_path: Path) -> None:
    outcome = _runner().run(_python_spec("raise SystemExit(3)", tmp_path), OutputCollector(), CancelToken())

    assert outcome.status is ExecutionStatus.FAILED
    assert outcome.exit_code == 3


def test_stdout_and_stderr_are_separated(tmp_path: Path) -> None:
    collector = OutputCollector()
    code = "import sys; print('out'); print('err', file=sys.stderr)"

    _runner().run(_python_spec(code, tmp_path), collector, CancelToken())

    assert collector.text(OutputStream.STDOUT) == "out\n"
    assert collector.text(OutputStream.STDERR) == "err\n"


def test_working_directory_is_respected(tmp_path: Path) -> None:
    collector = OutputCollector()

    _runner().run(_python_spec("import os; print(os.getcwd())", tmp_path), collector, CancelToken())

    assert Path(collector.text(OutputStream.STDOUT).strip()).resolve() == tmp_path.resolve()


def test_timeout_terminates_process(tmp_path: Path) -> None:
    started = time.monotonic()

    outcome = _runner().run(
        _python_spec("import time; time.sleep(60)", tmp_path, timeout_seconds=1), OutputCollector(), CancelToken()
    )

    assert outcome.status is ExecutionStatus.TIMED_OUT
    assert time.monotonic() - started < 15


def test_cancel_terminates_process(tmp_path: Path) -> None:
    token = CancelToken()
    timer = _cancel_later(token, 0.5)
    started = time.monotonic()

    outcome = _runner().run(_python_spec("import time; time.sleep(60)", tmp_path), OutputCollector(), token)
    timer.cancel()

    assert outcome.status is ExecutionStatus.CANCELLED
    assert time.monotonic() - started < 15


def test_output_is_truncated_at_limit(tmp_path: Path) -> None:
    collector = OutputCollector()
    code = "import sys; sys.stdout.write('x' * 50000); sys.stdout.flush(); sys.stderr.write('y' * 50000)"

    outcome = _runner().run(_python_spec(code, tmp_path, max_output_bytes=1_000), collector, CancelToken())

    notice = truncation_notice(1_000)
    stderr_text = collector.text(OutputStream.STDERR)
    assert outcome.output_truncated is True
    assert outcome.status is ExecutionStatus.SUCCEEDED
    assert stderr_text.count(notice) == 1
    assert len(collector.text(OutputStream.STDOUT)) + len(stderr_text.replace(notice, "")) == 1_000


def test_process_writing_beyond_limit_is_not_blocked(tmp_path: Path) -> None:
    code = "import sys\nfor _ in range(200):\n    sys.stdout.write('z' * 65536)\n"

    outcome = _runner().run(_python_spec(code, tmp_path, max_output_bytes=10), OutputCollector(), CancelToken())

    assert outcome.status is ExecutionStatus.SUCCEEDED
    assert outcome.output_truncated is True


def test_invalid_utf8_output_is_replaced(tmp_path: Path) -> None:
    collector = OutputCollector()
    code = "import sys; sys.stdout.buffer.write(b'ok\\xff\\xfe\\n')"

    _runner().run(_python_spec(code, tmp_path), collector, CancelToken())

    assert collector.text(OutputStream.STDOUT) == "ok\ufffd\ufffd\n"


def test_spawn_failure_returns_failed_outcome(tmp_path: Path) -> None:
    collector = OutputCollector()
    spec = CommandSpec(
        executable=tmp_path / "does-not-exist",
        arguments=(),
        working_directory=tmp_path,
        environment=_environment(),
        timeout_seconds=5,
        max_output_bytes=1_024,
    )

    outcome = _runner().run(spec, collector, CancelToken())

    assert outcome.status is ExecutionStatus.FAILED
    assert outcome.exit_code is None
    assert "Não foi possível iniciar o processo" in collector.text(OutputStream.STDERR)


@POSIX_ONLY
def test_cancel_kills_whole_process_tree(tmp_path: Path) -> None:
    pid_file = tmp_path / "child.pid"
    code = (
        "import subprocess, sys, time\n"
        "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
        f"open({str(pid_file)!r}, 'w').write(str(child.pid))\n"
        "time.sleep(120)\n"
    )
    token = CancelToken()
    result: dict[str, ExecutionStatus] = {}
    worker = threading.Thread(
        target=lambda: result.setdefault(
            "status", _runner().run(_python_spec(code, tmp_path), OutputCollector(), token).status
        )
    )
    worker.start()
    child_pid = int(_wait_for_file(pid_file))
    token.cancelled = True
    worker.join(timeout=20)

    assert result["status"] is ExecutionStatus.CANCELLED
    assert _wait_until_dead(child_pid)


@POSIX_ONLY
def test_lingering_grandchild_holding_pipes_does_not_hang_runner(tmp_path: Path) -> None:
    pid_file = tmp_path / "child.pid"
    code = (
        "import subprocess, sys\n"
        "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
        f"open({str(pid_file)!r}, 'w').write(str(child.pid))\n"
    )
    started = time.monotonic()

    outcome = _runner().run(_python_spec(code, tmp_path), OutputCollector(), CancelToken())

    assert outcome.status is ExecutionStatus.SUCCEEDED
    assert time.monotonic() - started < 15
    assert _wait_until_dead(int(pid_file.read_text()))


@POSIX_ONLY
def test_process_runs_in_new_session(tmp_path: Path) -> None:
    collector = OutputCollector()

    _runner().run(_python_spec("import os; print(os.getsid(0) == os.getpid())", tmp_path), collector, CancelToken())

    assert collector.text(OutputStream.STDOUT) == "True\n"


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="prlimit existe apenas no Linux")
def test_core_dumps_are_disabled_on_linux(tmp_path: Path) -> None:
    collector = OutputCollector()
    code = "import resource, time; time.sleep(0.3); print(resource.getrlimit(resource.RLIMIT_CORE))"

    _runner().run(_python_spec(code, tmp_path), collector, CancelToken())

    assert collector.text(OutputStream.STDOUT) == "(0, 0)\n"


def test_process_control_factory_selects_platform_strategy() -> None:
    assert isinstance(create_process_control("posix"), PosixProcessControl)
    assert isinstance(create_process_control("nt"), WindowsProcessControl)


def test_windows_control_uses_isolated_process_group() -> None:
    options = WindowsProcessControl().spawn_options()

    assert options.creation_flags == CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
    assert options.start_new_session is False


def test_taskkill_path_is_absolute(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SYSTEMROOT", "relative")

    assert str(taskkill_path()) == r"C:\Windows\System32\taskkill.exe"

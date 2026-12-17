from __future__ import annotations

import signal
import sys
from pathlib import Path

import pytest

from installer.errors import CommandFailedError
from installer.process import CommandRunner, display_command

pytestmark = pytest.mark.unit


def test_delegate_returns_child_exit_code_and_restores_interrupt_handler(tmp_path: Path) -> None:
    handler_before = signal.getsignal(signal.SIGINT)

    exit_code = CommandRunner().delegate([sys.executable, "-c", "raise SystemExit(3)"], cwd=tmp_path)

    assert exit_code == 3
    assert signal.getsignal(signal.SIGINT) is handler_before


def test_run_raises_on_failure(tmp_path: Path) -> None:
    with pytest.raises(CommandFailedError, match="código 2"):
        CommandRunner().run([sys.executable, "-c", "raise SystemExit(2)"], cwd=tmp_path)


def test_run_passes_environment_overrides(tmp_path: Path) -> None:
    script = "import os; raise SystemExit(0 if os.environ['ATROX_TEST_FLAG'] == 'sim' else 1)"

    CommandRunner().run([sys.executable, "-c", script], cwd=tmp_path, env={"ATROX_TEST_FLAG": "sim"})


def test_capture_returns_stdout_only_on_success(tmp_path: Path) -> None:
    runner = CommandRunner()

    assert runner.capture([sys.executable, "-c", "print('ok')"], cwd=tmp_path) == "ok\n"
    assert runner.capture([sys.executable, "-c", "raise SystemExit(1)"], cwd=tmp_path) is None


def test_missing_executable_is_reported_without_traceback(tmp_path: Path) -> None:
    missing = tmp_path / "inexistente"

    with pytest.raises(CommandFailedError, match="Não foi possível iniciar"):
        CommandRunner().delegate([missing], cwd=tmp_path)
    assert CommandRunner().capture([missing], cwd=tmp_path) is None


def test_display_command_quotes_arguments() -> None:
    assert display_command(["pip", "install", ".[gui]", "com espaço"]) == "pip install '.[gui]' 'com espaço'"


def test_empty_command_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="vazio"):
        CommandRunner().call([], cwd=tmp_path)

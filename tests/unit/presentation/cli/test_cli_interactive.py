from __future__ import annotations

from collections.abc import Callable, Iterator
from itertools import count

from atrox.presentation.cli.errors import ExitCode
from tests.unit.presentation.cli.cli_support import CliHarness, run_interactive


def _stepping_clock(step_seconds: float) -> Callable[[], float]:
    ticks: Iterator[int] = count()
    return lambda: next(ticks) * step_seconds


def test_interactive_authenticates_once_per_session(harness: CliHarness, password_line: str) -> None:
    harness.initialize()
    hasher = harness.graph.infra.password_hasher
    verifications_before = hasher.verify_calls

    exit_code, output = run_interactive(harness, f"{password_line}tools list\nprofiles list\nsair\n")

    assert exit_code == ExitCode.SUCCESS
    assert hasher.verify_calls - verifications_before == 1
    assert "Comandos disponíveis" in output
    assert "host-safe" in output
    assert "Sessão encerrada" in output


def test_interactive_accepts_prefixed_commands_and_reports_usage_errors(
    harness: CliHarness, password_line: str
) -> None:
    harness.initialize()

    _, output = run_interactive(harness, f"{password_line}atrox profiles list\ncomando-inexistente\nexit\n")

    assert "host-safe" in output
    assert "Uso inválido" in output


def test_interactive_lock_requires_password_again(harness: CliHarness, password_line: str) -> None:
    harness.initialize()

    _, output = run_interactive(harness, f"{password_line}bloquear\nprofiles list\n{password_line}sair\n")

    assert "Sessão bloqueada" in output
    assert "host-safe" in output


def test_interactive_idle_timeout_locks_session(harness: CliHarness, password_line: str) -> None:
    harness.initialize()
    hour = 3_600.0

    _, output = run_interactive(harness, f"{password_line}profiles list\n{password_line}sair\n", _stepping_clock(hour))

    assert "bloqueada por inatividade" in output
    assert "host-safe" in output


def test_interactive_allows_init_when_not_configured(harness: CliHarness, password_line: str) -> None:
    exit_code, output = run_interactive(harness, f"init\n{password_line * 2}sair\n")

    assert exit_code == ExitCode.SUCCESS
    assert "ainda não foi configurado" in output
    assert harness.graph.auth.is_initialized


def test_interactive_exits_on_end_of_input(harness: CliHarness, password_line: str) -> None:
    harness.initialize()

    exit_code, output = run_interactive(harness, password_line)

    assert exit_code == ExitCode.SUCCESS
    assert "Sessão encerrada" in output


def test_interactive_stops_after_failed_authentication(harness: CliHarness) -> None:
    harness.initialize()

    exit_code, output = run_interactive(harness, "Errada-Senha-11!\n" * 3)

    assert exit_code == ExitCode.AUTHENTICATION
    assert "Credenciais inválidas" in output

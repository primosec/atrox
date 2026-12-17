from __future__ import annotations

from typer.testing import CliRunner

from atrox import __version__
from atrox.bootstrap.container import Container
from atrox.presentation.cli.app import app
from atrox.presentation.cli.context import CliState
from atrox.presentation.cli.errors import ExitCode
from tests.unit.presentation.cli.cli_support import TERMINAL_COLUMNS, CliHarness


def _unavailable_container() -> Container:
    raise AssertionError("O comando não deveria construir o container")


def test_version_does_not_build_container() -> None:
    result = CliRunner().invoke(app, ["version"], obj=CliState(_unavailable_container))

    assert result.exit_code == ExitCode.SUCCESS
    assert f"ATROX {__version__}" in result.output
    assert "Python" in result.output


def test_root_help_lists_command_groups() -> None:
    result = CliRunner().invoke(app, ["--help"], env={"COLUMNS": TERMINAL_COLUMNS})

    assert result.exit_code == ExitCode.SUCCESS
    for command in ("init", "doctor", "tools", "run", "labs", "backup", "config"):
        assert command in result.output


def test_doctor_runs_without_authentication(harness: CliHarness) -> None:
    harness.initialize()

    result = harness.invoke(["doctor"])

    assert result.exit_code == ExitCode.SUCCESS
    assert "Diagnóstico do ambiente" in result.output
    assert "Criptografia SQLCipher" in result.output
    assert "Virtualização QEMU/KVM" in result.output
    assert "Senha do ATROX" not in result.output
    assert not harness.graph.session.is_open


def test_doctor_reports_missing_initialization(harness: CliHarness) -> None:
    result = harness.invoke(["doctor"])

    assert result.exit_code == ExitCode.SUCCESS
    assert "Não configurada" in result.output


def test_labs_status_does_not_require_authentication(harness: CliHarness) -> None:
    harness.initialize()

    result = harness.invoke(["labs", "status"])

    assert result.exit_code == ExitCode.SUCCESS
    assert "Operacional" in result.output
    assert not harness.graph.session.is_open


def test_password_is_never_accepted_as_argument(harness: CliHarness) -> None:
    harness.initialize()

    result = harness.invoke(["login", "--password", "Atrox-Lab-2026!"])

    assert result.exit_code == ExitCode.INVALID_INPUT
    assert not harness.graph.session.is_open

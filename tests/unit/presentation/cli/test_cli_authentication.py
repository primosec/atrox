from __future__ import annotations

from datetime import timedelta

import pytest

from atrox.application.common import AppPaths
from atrox.domain.entities import LockoutState
from atrox.presentation.cli.errors import ExitCode
from tests.fakes import STRONG_PASSWORD, build_fake_infrastructure, build_service_graph
from tests.unit.presentation.cli.cli_support import CliHarness


@pytest.mark.parametrize("command", [["tools", "list"], ["dashboard"], ["login"], ["history"]])
def test_commands_require_initialization(harness: CliHarness, command: list[str]) -> None:
    result = harness.invoke(command)

    assert result.exit_code == ExitCode.AUTHENTICATION
    assert "ainda não foi configurado" in result.output
    assert "atrox init" in result.output


def test_init_creates_vault_and_opens_session(harness: CliHarness, password_line: str) -> None:
    result = harness.invoke(["init"], input_text=password_line * 2)

    assert result.exit_code == ExitCode.SUCCESS
    assert "não poderá ser aberto" in result.output
    assert "SQLCipher disponível" in result.output
    assert "Configuração concluída" in result.output
    assert harness.graph.auth.is_initialized
    assert harness.graph.session.is_open
    assert STRONG_PASSWORD not in result.output


def test_init_retries_after_mismatch(harness: CliHarness, password_line: str) -> None:
    result = harness.invoke(["init"], input_text=f"{password_line}Diferente-Senha-77!\n{password_line * 2}")

    assert result.exit_code == ExitCode.SUCCESS
    assert "não conferem" in result.output
    assert harness.graph.auth.is_initialized


def test_init_rejects_weak_passwords_after_limit(harness: CliHarness) -> None:
    result = harness.invoke(["init"], input_text="fraca\nfraca\n" * 3)

    assert result.exit_code == ExitCode.INVALID_INPUT
    assert "Senha recusada" in result.output
    assert not harness.graph.auth.is_initialized


def test_init_refuses_when_already_initialized(harness: CliHarness) -> None:
    harness.initialize()

    result = harness.invoke(["init"])

    assert result.exit_code == ExitCode.CONFLICT
    assert "já foi configurado" in result.output


def test_init_without_encryption_requires_confirmation(cli_paths: AppPaths) -> None:
    graph = build_service_graph(build_fake_infrastructure(cli_paths, encryption_available=False))
    harness = CliHarness(graph)

    result = harness.invoke(["init"], input_text="n\n")

    assert result.exit_code == ExitCode.DECLINED
    assert "sem criptografia" in result.output
    assert not graph.auth.is_initialized


def test_login_authenticates_with_hidden_prompt(harness: CliHarness, password_line: str) -> None:
    harness.initialize()

    result = harness.invoke(["login"], input_text=password_line)

    assert result.exit_code == ExitCode.SUCCESS
    assert "Sessão autenticada" in result.output
    assert STRONG_PASSWORD not in result.output


def test_login_fails_with_generic_message(harness: CliHarness) -> None:
    harness.initialize()

    result = harness.invoke(["login"], input_text="Errada-Senha-11!\n" * 3)

    assert result.exit_code == ExitCode.AUTHENTICATION
    assert "Credenciais inválidas" in result.output
    assert not harness.graph.session.is_open


def test_locked_account_shows_remaining_seconds(harness: CliHarness) -> None:
    harness.initialize()
    vault = harness.graph.infra.vault
    now = harness.graph.infra.clock.now()
    vault.save(vault.load().with_lockout(LockoutState(6, now + timedelta(seconds=45)), now))

    result = harness.invoke(["tools", "list"])

    assert result.exit_code == ExitCode.AUTHENTICATION
    assert "45 segundos" in result.output


def test_passwd_changes_password_with_single_current_prompt(harness: CliHarness, password_line: str) -> None:
    harness.initialize()
    new_password = "Nova-Senha-Forte-2027!"

    result = harness.invoke(["passwd"], input_text=f"{password_line}{new_password}\n{new_password}\n")

    assert result.exit_code == ExitCode.SUCCESS
    assert "Senha alterada" in result.output
    harness.graph.auth.logout()
    harness.graph.auth.login(new_password)

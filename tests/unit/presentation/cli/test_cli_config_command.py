from __future__ import annotations

import pytest

from atrox.presentation.cli.errors import ExitCode
from tests.unit.presentation.cli.cli_support import CliHarness


def test_config_show_lists_dotted_keys(authenticated_harness: CliHarness) -> None:
    result = authenticated_harness.invoke(["config", "show"])

    assert result.exit_code == ExitCode.SUCCESS
    assert "security.idle_lock_minutes" in result.output
    assert "virtualization.connection_uri" in result.output


def test_config_set_updates_value(authenticated_harness: CliHarness) -> None:
    result = authenticated_harness.invoke(["config", "set", "security.idle_lock_minutes", "5"])

    assert result.exit_code == ExitCode.SUCCESS
    assert "security.idle_lock_minutes = 5" in result.output
    assert authenticated_harness.graph.infra.settings_store.load().security.idle_lock_minutes == 5


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("security.idle_lock_minutes", "99999", "Tempo de bloqueio por inatividade inválido"),
        ("security.idle_lock_minutes", "dez", "informe um número inteiro"),
        ("scanner.follow_symlinks", "talvez", "use true ou false"),
        ("interface.theme", "neon", "Tema inválido"),
        ("security.inexistente", "1", "Chave de configuração desconhecida"),
        ("geral", "1", "seção.chave"),
    ],
)
def test_config_set_reports_validation_errors(
    authenticated_harness: CliHarness, key: str, value: str, message: str
) -> None:
    result = authenticated_harness.invoke(["config", "set", key, value])

    assert result.exit_code == ExitCode.CONFIGURATION
    assert "Configuração inválida" in result.output
    assert message in result.output
    assert "Traceback" not in result.output
    assert authenticated_harness.graph.infra.settings_store.saved == []

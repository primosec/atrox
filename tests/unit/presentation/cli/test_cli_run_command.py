from __future__ import annotations

from pathlib import Path

from atrox.domain.value_objects import ExecutionStatus, OutputStream, RiskLevel
from atrox.presentation.cli.errors import ExitCode
from tests.fakes import make_tool
from tests.unit.presentation.cli.cli_support import CliHarness, host_ready_tool


def test_run_shows_plan_and_blocks_without_profile(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    tool = graph.add_tool(make_tool(tmp_path / "web"))

    result = authenticated_harness.invoke(["run", str(tool.id)])

    assert result.exit_code == ExitCode.BLOCKED
    assert "Revisão de execução" in result.output
    assert "Bloqueios" in result.output
    assert "Nenhum perfil de execução associado" in result.output
    assert graph.infra.runner.specs == []


def test_run_blocks_isolated_profiles_in_development(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    tool = host_ready_tool(graph, tmp_path / "web", execution_profile_id=graph.profile("vm-lab").id)

    result = authenticated_harness.invoke(["run", str(tool.id)])

    assert result.exit_code == ExitCode.BLOCKED
    assert "em desenvolvimento" in result.output
    assert graph.infra.runner.specs == []


def test_run_requires_confirmation(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    tool = host_ready_tool(graph, tmp_path / "web")

    result = authenticated_harness.invoke(["run", str(tool.id)], input_text="\n")

    assert result.exit_code == ExitCode.DECLINED
    assert "Operação cancelada" in result.output
    assert graph.infra.runner.specs == []


def test_run_streams_output_after_confirmation(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    tool = host_ready_tool(graph, tmp_path / "web")
    graph.infra.runner.output = [(OutputStream.STDOUT, "resultado ok\n"), (OutputStream.STDERR, "\x1b[2Javiso\n")]

    result = authenticated_harness.invoke(["run", str(tool.id), "--", "--alvo", "10.0.0.5"], input_text="s\n")

    assert result.exit_code == ExitCode.SUCCESS
    assert "Executável" in result.output
    assert "/usr/bin/python3" in result.output
    assert "resultado ok" in result.output
    assert "aviso" in result.output
    assert "\x1b[2J" not in result.output
    assert "Resultado da execução" in result.output
    assert graph.infra.runner.specs[0].arguments[-2:] == ("--alvo", "10.0.0.5")


def test_run_propagates_failure_status(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    tool = host_ready_tool(graph, tmp_path / "web")
    graph.infra.runner.status = ExecutionStatus.FAILED
    graph.infra.runner.exit_code = 3

    result = authenticated_harness.invoke(["run", str(tool.id)], input_text="s\n")

    assert result.exit_code == ExitCode.FAILURE
    assert "Falhou" in result.output


def test_high_risk_run_requires_typing_tool_name(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    tool = host_ready_tool(graph, tmp_path / "web", risk_level=RiskLevel.HIGH)

    declined = authenticated_harness.invoke(["run", str(tool.id)], input_text="s\n")
    assert declined.exit_code == ExitCode.DECLINED
    assert graph.infra.runner.specs == []

    accepted = authenticated_harness.invoke(["run", str(tool.id)], input_text=f"{tool.name}\n")
    assert accepted.exit_code == ExitCode.SUCCESS
    assert len(graph.infra.runner.specs) == 1


def test_run_plan_redacts_secret_arguments(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    tool = host_ready_tool(graph, tmp_path / "web")

    result = authenticated_harness.invoke(
        ["run", str(tool.id), "--", "--password", "segredo-super-123"], input_text="n\n"
    )

    assert "segredo-super-123" not in result.output
    assert "[REDACTED]" in result.output

from __future__ import annotations

from pathlib import Path

from atrox.domain.entities import ParameterKind, ToolParameter
from atrox.domain.value_objects import ExecutionStatus, OutputFormat, OutputStream, RiskLevel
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


def test_run_binds_manifest_parameters_from_param_options(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    sample = tmp_path / "amostra.bin"
    graph.infra.path_inspector.files.add(sample)
    parameters = (
        ToolParameter("file", ParameterKind.FILE, flag="--file", required=True),
        ToolParameter("mode", ParameterKind.CHOICE, flag="--mode", choices=("rapido", "completo"), default="rapido"),
    )
    tool = host_ready_tool(graph, tmp_path / "hash", parameters=parameters)

    result = authenticated_harness.invoke(
        ["run", str(tool.id), "--param", f"file={sample}", "--param", "mode=completo", "--", "-v"], input_text="s\n"
    )

    assert result.exit_code == ExitCode.SUCCESS
    assert graph.infra.runner.specs[0].arguments[-3:] == (f"--file={sample}", "--mode=completo", "-v")


def test_run_blocks_when_required_parameter_is_missing(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    parameter = ToolParameter("file", ParameterKind.FILE, label="Arquivo", flag="--file", required=True)
    tool = host_ready_tool(graph, tmp_path / "hash", parameters=(parameter,))

    result = authenticated_harness.invoke(["run", str(tool.id)])

    assert result.exit_code == ExitCode.BLOCKED
    assert "Parâmetro obrigatório não informado: Arquivo" in result.output
    assert graph.infra.runner.specs == []


def test_run_rejects_malformed_param_option(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    tool = host_ready_tool(authenticated_harness.graph, tmp_path / "hash")

    result = authenticated_harness.invoke(["run", str(tool.id), "--param", "semigual"])

    assert result.exit_code == ExitCode.INVALID_INPUT
    assert "Use --param nome=valor" in result.output


def test_run_shows_structured_result_as_text(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    tool = host_ready_tool(graph, tmp_path / "hash", output_format=OutputFormat.JSON)
    graph.infra.result_files.next_content = b'{"SHA-256": "e3b0c442", "[bold]Marca[/bold]": "token=abc123"}'

    result = authenticated_harness.invoke(["run", str(tool.id)], input_text="s\n")

    assert result.exit_code == ExitCode.SUCCESS
    assert "Resultado estruturado" in result.output
    assert "JSON em ATROX_RESULT_FILE, até 64.0 KiB" in result.output
    assert "Resultado (produzido pela ferramenta)" in result.output
    assert "e3b0c442" in result.output
    assert "[bold]Marca[/bold]" in result.output
    assert "abc123" not in result.output


def test_run_reports_discarded_result(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    tool = host_ready_tool(graph, tmp_path / "hash", output_format=OutputFormat.JSON)
    graph.infra.result_files.next_content = b"[1, 2, 3]"

    result = authenticated_harness.invoke(["run", str(tool.id)], input_text="s\n")

    assert "Resultado descartado: não é um objeto JSON válido em UTF-8" in result.output


def test_run_without_declared_output_shows_no_result_panel(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    tool = host_ready_tool(authenticated_harness.graph, tmp_path / "web")

    result = authenticated_harness.invoke(["run", str(tool.id)], input_text="s\n")

    assert "não declarado no manifesto" in result.output
    assert "Resultado (produzido pela ferramenta)" not in result.output

from __future__ import annotations

from pathlib import Path

from atrox.domain.entities import ExecutionRecord, ParameterKind, ResultField, ToolParameter
from atrox.domain.value_objects import (
    ExecutionStatus,
    OutputFormat,
    ResultStatus,
    RiskLevel,
    SemanticVersion,
    ToolIdentifier,
)
from atrox.presentation.cli.errors import ExitCode
from tests.fakes import DEFAULT_NOW, content_hash, make_tool
from tests.unit.presentation.cli.cli_support import CliHarness


def test_tools_list_reports_empty_catalog(authenticated_harness: CliHarness) -> None:
    result = authenticated_harness.invoke(["tools", "list"])

    assert result.exit_code == ExitCode.SUCCESS
    assert "Nenhuma ferramenta encontrada" in result.output


def test_tools_list_shows_catalog_entries(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    recon = graph.category("recon")
    graph.add_tool(make_tool(tmp_path / "subfinder", name="subfinder", category_id=recon.id, tags=frozenset({"dns"})))
    graph.add_tool(make_tool(tmp_path / "dumper", name="dumper", source_path=tmp_path / "dumper"))

    result = authenticated_harness.invoke(["tools", "list"])

    assert result.exit_code == ExitCode.SUCCESS
    assert "subfinder" in result.output
    assert "dumper" in result.output
    assert "recon" in result.output
    assert "2 ferramenta(s)" in result.output


def test_tools_list_filters_by_category(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    graph.add_tool(make_tool(tmp_path / "subfinder", name="subfinder", category_id=graph.category("recon").id))
    graph.add_tool(make_tool(tmp_path / "volatility", name="volatility", category_id=graph.category("forensics").id))

    result = authenticated_harness.invoke(["tools", "list", "--category", "forensics"])

    assert "volatility" in result.output
    assert "subfinder" not in result.output


def test_tools_list_rejects_unknown_category(authenticated_harness: CliHarness) -> None:
    result = authenticated_harness.invoke(["tools", "list", "--category", "inexistente"])

    assert result.exit_code == ExitCode.NOT_FOUND
    assert "Categoria não encontrado" in result.output


def test_tools_show_displays_details(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    tool = authenticated_harness.graph.add_tool(make_tool(tmp_path / "web", description="Scanner web autorizado"))

    result = authenticated_harness.invoke(["tools", "show", str(tool.id)])

    assert result.exit_code == ExitCode.SUCCESS
    assert "Scanner web autorizado" in result.output
    assert str(tmp_path / "web" / "main.py") in result.output
    assert "Nenhuma execução registrada" in result.output


def test_tools_show_unknown_id_is_not_found(authenticated_harness: CliHarness) -> None:
    result = authenticated_harness.invoke(["tools", "show", "999"])

    assert result.exit_code == ExitCode.NOT_FOUND
    assert "Traceback" not in result.output


def test_tools_edit_updates_metadata(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    tool = graph.add_tool(make_tool(tmp_path / "web"))

    result = authenticated_harness.invoke(
        ["tools", "edit", str(tool.id), "--risk", "high", "--tags", "web, http", "--name", "web-audit"]
    )

    stored = graph.stored_tool(tool.id or 0)
    assert result.exit_code == ExitCode.SUCCESS
    assert stored.name == "web-audit"
    assert stored.risk_level is RiskLevel.HIGH
    assert stored.tags == frozenset({"web", "http"})


def test_tools_edit_without_changes_is_rejected(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    tool = authenticated_harness.graph.add_tool(make_tool(tmp_path / "web"))

    result = authenticated_harness.invoke(["tools", "edit", str(tool.id)])

    assert result.exit_code == ExitCode.INVALID_INPUT


def test_assigning_host_profile_requires_confirmation(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    tool = graph.add_tool(make_tool(tmp_path / "web"))
    graph.infra.file_hasher.set(tmp_path / "web" / "main.py", content_hash("reviewed"))

    declined = authenticated_harness.invoke(["tools", "profile", str(tool.id), "host-safe"], input_text="n\n")
    assert declined.exit_code == ExitCode.DECLINED
    assert graph.stored_tool(tool.id or 0).execution_profile_id is None

    accepted = authenticated_harness.invoke(["tools", "profile", str(tool.id), "host-safe"], input_text="s\n")
    assert accepted.exit_code == ExitCode.SUCCESS
    assert graph.stored_tool(tool.id or 0).execution_profile_id == graph.profile("host-safe").id


def test_tools_remove_requires_confirmation(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    tool = graph.add_tool(make_tool(tmp_path / "web"))

    result = authenticated_harness.invoke(["tools", "remove", str(tool.id)], input_text="\n")

    assert result.exit_code == ExitCode.DECLINED
    assert graph.stored_tool(tool.id or 0).name == tool.name


def test_profiles_list_marks_isolated_profiles_in_development(authenticated_harness: CliHarness) -> None:
    result = authenticated_harness.invoke(["profiles", "list"])

    assert result.exit_code == ExitCode.SUCCESS
    assert "host-safe" in result.output
    assert "Em desenvolvimento" in result.output
    assert "Sem execução" in result.output


def test_tools_show_displays_manifest_suggestion_as_not_approved(
    authenticated_harness: CliHarness, tmp_path: Path
) -> None:
    tool = authenticated_harness.graph.add_tool(
        make_tool(
            tmp_path / "hash",
            manifest_id=ToolIdentifier("forensics.hash_identifier"),
            suggested_profile="host-safe",
            minimum_atrox_version=SemanticVersion(0, 1, 0),
        )
    )

    result = authenticated_harness.invoke(["tools", "show", str(tool.id)])

    assert result.exit_code == ExitCode.SUCCESS
    assert "forensics.hash_identifier" in result.output
    assert "0.1.0" in result.output
    assert f"host-safe (sugestão do manifesto, não aprovada: atrox tools approve {tool.id})" in result.output


def test_tools_approve_applies_suggested_profile_after_confirmation(
    authenticated_harness: CliHarness, tmp_path: Path
) -> None:
    graph = authenticated_harness.graph
    tool = graph.add_tool(make_tool(tmp_path / "hash", suggested_profile="host-safe"))
    graph.infra.file_hasher.set(tmp_path / "hash" / "main.py", content_hash("reviewed"))

    declined = authenticated_harness.invoke(["tools", "approve", str(tool.id)], input_text="n\n")
    assert declined.exit_code == ExitCode.DECLINED
    assert "O manifesto não é confiável" in declined.output
    assert graph.stored_tool(tool.id or 0).execution_profile_id is None

    accepted = authenticated_harness.invoke(["tools", "approve", str(tool.id)], input_text="s\n")
    stored = graph.stored_tool(tool.id or 0)
    assert accepted.exit_code == ExitCode.SUCCESS
    assert stored.execution_profile_id == graph.profile("host-safe").id
    assert stored.content_hash == content_hash("reviewed")

    shown = authenticated_harness.invoke(["tools", "show", str(tool.id)])
    assert "host-safe (aprovado)" in shown.output
    assert "host-safe (aprovado em " in shown.output


def test_tools_approve_without_suggestion_is_invalid_input(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    tool = authenticated_harness.graph.add_tool(make_tool(tmp_path / "web"))

    result = authenticated_harness.invoke(["tools", "approve", str(tool.id)])

    assert result.exit_code == ExitCode.INVALID_INPUT
    assert "não sugere um perfil válido" in result.output


def test_tools_show_lists_manifest_parameters(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    parameters = (
        ToolParameter("file", ParameterKind.FILE, label="Arquivo para analisar", flag="--file", required=True),
        ToolParameter("count", ParameterKind.INTEGER, flag="--count", minimum=1, maximum=5, default="2"),
        ToolParameter("target", ParameterKind.TEXT),
    )
    tool = authenticated_harness.graph.add_tool(make_tool(tmp_path / "hash", parameters=parameters))

    result = authenticated_harness.invoke(["tools", "show", str(tool.id)])

    assert result.exit_code == ExitCode.SUCCESS
    assert "Parâmetros do manifesto" in result.output
    assert "Arquivo para analisar" in result.output
    assert "caminho absoluto existente" in result.output
    assert "1..5" in result.output
    assert "posicional" in result.output


def _approve(harness: CliHarness, tool_id: int, entry: Path) -> None:
    graph = harness.graph
    graph.infra.path_inspector.files.add(entry)
    graph.infra.file_hasher.set(entry, content_hash("reviewed"))
    graph.catalog.assign_profile(tool_id, graph.profile("host-safe").id)


def test_tools_show_renders_tool_page_for_reviewed_tool(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    parameters = (ToolParameter("file", ParameterKind.FILE, flag="--file", required=True),)
    tool = graph.add_tool(make_tool(tmp_path / "hash", name="Hash Identifier", parameters=parameters))
    _approve(authenticated_harness, tool.id or 0, tmp_path / "hash" / "main.py")
    log = Path("/fake/data/logs/executions/hash.log")
    with graph.session.unit_of_work() as uow:
        uow.executions.add(
            ExecutionRecord(
                tool_id=tool.id or 0,
                profile_id=graph.profile("host-safe").id or 0,
                status=ExecutionStatus.SUCCEEDED,
                started_at=DEFAULT_NOW,
                finished_at=DEFAULT_NOW,
                exit_code=0,
                log_path=log,
            )
        )
        uow.commit()
    graph.infra.execution_logs.contents[log] = "[stdout] sha256 e3b0c442\n[stdout] api_key=XYZ987\n"

    result = authenticated_harness.invoke(["tools", "show", str(tool.id)])

    assert result.exit_code == ExitCode.SUCCESS
    assert "ATROX / Ferramentas / Hash Identifier" in result.output
    assert "Revisada" in result.output
    assert "Hash revisado confere" in result.output
    assert "host-safe (aprovado em " in result.output
    assert "Última execução" in result.output
    assert "[stdout] sha256 e3b0c442" in result.output
    assert "XYZ987" not in result.output
    assert f"atrox run {tool.id} --param file=/caminho/absoluto/arquivo" in result.output


def test_tools_show_points_pending_tool_to_approval(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    tool = graph.add_tool(make_tool(tmp_path / "hash", suggested_profile="host-safe"))
    graph.infra.path_inspector.files.add(tmp_path / "hash" / "main.py")
    graph.infra.file_hasher.set(tmp_path / "hash" / "main.py", content_hash("v1"))

    result = authenticated_harness.invoke(["tools", "show", str(tool.id)])

    assert "Revisão pendente" in result.output
    assert "Hash ainda não revisado" in result.output
    assert f"atrox tools approve {tool.id}" in result.output


def test_tools_show_reports_changed_entrypoint(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    tool = graph.add_tool(make_tool(tmp_path / "hash"))
    _approve(authenticated_harness, tool.id or 0, tmp_path / "hash" / "main.py")
    graph.infra.file_hasher.set(tmp_path / "hash" / "main.py", content_hash("tampered"))

    result = authenticated_harness.invoke(["tools", "show", str(tool.id)])

    assert "Alterada desde a revisão" in result.output
    assert "Arquivo de entrada alterado desde a revisão" in result.output
    assert "rode atrox scan e aprove o perfil novamente" in result.output


def test_tools_show_reports_missing_entrypoint(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    tool = authenticated_harness.graph.add_tool(make_tool(tmp_path / "hash"))

    result = authenticated_harness.invoke(["tools", "show", str(tool.id)])

    assert "Indisponível" in result.output
    assert "Arquivo de entrada não encontrado" in result.output


def test_tools_show_displays_last_structured_result(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    graph = authenticated_harness.graph
    tool = graph.add_tool(make_tool(tmp_path / "hash", output_format=OutputFormat.JSON))
    with graph.session.unit_of_work() as uow:
        uow.executions.add(
            ExecutionRecord(
                tool_id=tool.id or 0,
                profile_id=graph.profile("host-safe").id or 0,
                status=ExecutionStatus.SUCCEEDED,
                started_at=DEFAULT_NOW,
                finished_at=DEFAULT_NOW,
                exit_code=0,
                result_status=ResultStatus.CAPTURED,
                result_fields=(ResultField("SHA-256", "e3b0c442"),),
            )
        )
        uow.commit()

    result = authenticated_harness.invoke(["tools", "show", str(tool.id)])

    assert "Resultado (produzido pela ferramenta)" in result.output
    assert "Resultado capturado: 1 campo(s)" in result.output
    assert "e3b0c442" in result.output

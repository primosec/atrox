from __future__ import annotations

from datetime import date
from pathlib import Path, PurePosixPath

import pytest

from atrox.application.dto import ScaffoldReport
from atrox.domain.entities import ToolBlueprint
from atrox.domain.value_objects import RiskLevel, SemanticVersion
from atrox.presentation.cli.errors import ExitCode
from atrox.presentation.cli.formatters.scaffold import next_steps
from tests.unit.presentation.cli.cli_support import CliHarness

pytestmark = pytest.mark.unit

ROOT = Path("/lab/CyberSec")


def report(*, root_monitored: bool, root: Path = ROOT) -> ScaffoldReport:
    blueprint = ToolBlueprint(
        category="forensics",
        folder_name="hash_identifier",
        display_name="Hash Identifier",
        description="Calcula hashes",
        suggested_profile="host-safe",
        minimum_atrox_version=SemanticVersion(0, 1, 0),
        created_on=date(2026, 12, 18),
    )
    return ScaffoldReport(
        blueprint=blueprint,
        location=root / "Forensics" / "hash_identifier",
        root=root,
        risk_level=RiskLevel.LOW,
        files=(PurePosixPath("main.py"),),
        root_monitored=root_monitored,
        description_pending=False,
    )


def test_new_tool_creates_structure_in_monitored_directory(authenticated_harness: CliHarness) -> None:
    authenticated_harness.graph.scanner.add_directory(ROOT)

    result = authenticated_harness.invoke(["new-tool", "forensics", "hash_identifier", "-d", "Calcula hashes"])

    assert result.exit_code == ExitCode.SUCCESS
    assert "Nova ferramenta gerada" in result.output
    assert "forensics.hash_identifier" in result.output
    assert str(ROOT / "Forensics" / "hash_identifier") in result.output
    assert "atrox-tool.toml" in result.output
    assert "tests/test_main.py" in result.output
    assert "atrox scan" in result.output
    assert "atrox tools approve" in result.output
    assert "atrox dirs add" not in result.output
    assert "Descrição provisória" not in result.output
    assert ROOT / "Forensics" / "hash_identifier" in authenticated_harness.graph.infra.scaffold_writer.written


def test_new_tool_with_unmonitored_root_suggests_adding_it(authenticated_harness: CliHarness) -> None:
    result = authenticated_harness.invoke(["new-tool", "recon", "dns-probe", "--root", "/lab/Novo", "--name", "DNS"])

    assert result.exit_code == ExitCode.SUCCESS
    assert "atrox dirs add /lab/Novo" in result.output
    assert "recon.dns_probe" in result.output
    assert "Descrição provisória" in result.output


def test_new_tool_warns_that_malware_never_runs_on_host(authenticated_harness: CliHarness) -> None:
    authenticated_harness.graph.scanner.add_directory(ROOT)

    result = authenticated_harness.invoke(["new-tool", "malware", "unpacker"])

    assert result.exit_code == ExitCode.SUCCESS
    assert "malware-analysis-vm" in result.output
    assert "nunca executa no host" in result.output


def test_new_tool_rejects_unknown_category(authenticated_harness: CliHarness) -> None:
    result = authenticated_harness.invoke(["new-tool", "red-team", "probe", "--root", "/lab/Novo"])

    assert result.exit_code == ExitCode.INVALID_INPUT
    assert "Categoria desconhecida" in result.output


def test_new_tool_rejects_path_traversal_name(authenticated_harness: CliHarness) -> None:
    result = authenticated_harness.invoke(["new-tool", "recon", "../../etc", "--root", "/lab/Novo"])

    assert result.exit_code == ExitCode.INVALID_INPUT
    assert "Nome de ferramenta inválido" in result.output
    assert authenticated_harness.graph.infra.scaffold_writer.written == {}


def test_new_tool_reports_conflict_for_existing_folder(authenticated_harness: CliHarness) -> None:
    graph = authenticated_harness.graph
    graph.scanner.add_directory(ROOT)
    graph.infra.scaffold_writer.taken.add(ROOT / "Recon" / "probe")

    result = authenticated_harness.invoke(["new-tool", "recon", "probe"])

    assert result.exit_code == ExitCode.CONFLICT
    assert "mesmo nome" in result.output


def test_new_tool_without_monitored_directory_asks_for_root(authenticated_harness: CliHarness) -> None:
    result = authenticated_harness.invoke(["new-tool", "recon", "probe"])

    assert result.exit_code == ExitCode.INVALID_INPUT
    assert "Nenhum diretório monitorado" in result.output


def test_new_tool_requires_authentication(harness: CliHarness, password_line: str) -> None:
    harness.initialize()

    result = harness.invoke(["new-tool", "recon", "probe", "--root", "/lab/Novo"], input_text=password_line)

    assert result.exit_code == ExitCode.SUCCESS
    assert "Senha" in result.output
    assert "recon.probe" in result.output


def test_next_steps_quote_paths_for_the_shell() -> None:
    steps = next_steps(report(root_monitored=False, root=Path("/lab/minhas ferramentas")))

    assert steps[0] == "Monitore a pasta raiz: atrox dirs add '/lab/minhas ferramentas'"
    assert "cd '/lab/minhas ferramentas/Forensics/hash_identifier' && ruff format --check ." in steps[2]


def test_next_steps_skip_monitoring_when_root_is_monitored() -> None:
    steps = next_steps(report(root_monitored=True))

    assert not any("dirs add" in step for step in steps)
    assert steps[-1] == "Execute com plano e confirmação: atrox run <ID> --param target=exemplo"


def test_help_lists_new_tool(harness: CliHarness) -> None:
    result = harness.invoke(["--help"])

    assert "new-tool" in result.output

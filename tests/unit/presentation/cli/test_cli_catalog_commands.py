from __future__ import annotations

from pathlib import Path

from atrox.domain.entities import PathSkipped, ScanFailed, ScanProgress, SkipReason, ToolDiscovered, ToolManifest
from atrox.presentation.cli.errors import ExitCode
from tests.fakes import make_discovered
from tests.unit.presentation.cli.cli_support import CliHarness


def test_dirs_add_and_list(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    root = tmp_path / "ferramentas"

    added = authenticated_harness.invoke(["dirs", "add", str(root)])
    listed = authenticated_harness.invoke(["dirs", "list"])

    assert added.exit_code == ExitCode.SUCCESS
    assert "Diretório adicionado" in added.output
    assert str(root) in listed.output


def test_scan_without_directories_explains_next_step(authenticated_harness: CliHarness) -> None:
    result = authenticated_harness.invoke(["scan"])

    assert result.exit_code == ExitCode.SUCCESS
    assert "atrox dirs add" in result.output


def test_scan_prints_report_with_skipped_and_failures(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    root = tmp_path / "ferramentas"
    authenticated_harness.graph.scanner.add_directory(root)
    authenticated_harness.graph.infra.file_scanner.script(
        root,
        ScanProgress(directories_visited=3, files_seen=12),
        ToolDiscovered(make_discovered(root / "recon" / "subfinder", category_hint="recon")),
        PathSkipped(root / "link", SkipReason.SYMLINK),
        ScanFailed(root / "bloqueado", "Permissão negada"),
    )

    result = authenticated_harness.invoke(["scan"])

    assert result.exit_code == ExitCode.SUCCESS
    assert "Relatório da varredura" in result.output
    assert "Concluída" in result.output
    assert "Permissão negada" in result.output
    assert str(root / "bloqueado") in result.output
    assert len(authenticated_harness.graph.catalog.search()) == 1


def test_dashboard_shows_summary_and_warnings(authenticated_harness: CliHarness) -> None:
    result = authenticated_harness.invoke(["dashboard"])

    assert result.exit_code == ExitCode.SUCCESS
    assert "Painel ATROX" in result.output
    assert "Nenhum diretório de ferramentas configurado" in result.output


def test_audit_lists_recent_events(authenticated_harness: CliHarness) -> None:
    result = authenticated_harness.invoke(["audit"])

    assert result.exit_code == ExitCode.SUCCESS
    assert "vault_initialized" in result.output


def test_reports_create_from_multiline_prompt(authenticated_harness: CliHarness) -> None:
    result = authenticated_harness.invoke(
        ["reports", "create", "--title", "Teste interno", "--scope", "lab"],
        input_text="## Resultado\nSem achados.\n.\n",
    )

    assert result.exit_code == ExitCode.SUCCESS
    assert "Relatório criado" in result.output
    assert authenticated_harness.graph.reports.recent()[0].scope == "lab"


def test_scan_prints_manifest_warnings(authenticated_harness: CliHarness, tmp_path: Path) -> None:
    root = tmp_path / "ferramentas"
    authenticated_harness.graph.scanner.add_directory(root)
    manifest = ToolManifest(category="malware-research")
    authenticated_harness.graph.infra.file_scanner.script(
        root, ToolDiscovered(make_discovered(root / "scripts" / "hash", category_hint="scripts", manifest=manifest))
    )

    result = authenticated_harness.invoke(["scan"])

    assert result.exit_code == ExitCode.SUCCESS
    assert "Avisos do manifesto" in result.output
    assert "interpretada como malware" in result.output

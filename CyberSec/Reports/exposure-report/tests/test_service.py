from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest

from exposure_report.application.options import ReportOptions
from exposure_report.domain.assets import AssetKind
from exposure_report.domain.errors import InputDirectoryError, InvalidInputError, OutputDirectoryError
from exposure_report.domain.severity import Severity
from exposure_report.domain.sources import SkippedFile, SkipReason
from exposure_report.rendering.presentation import status
from tests import samples
from tests.fakes import TOOL_ROOT, CountingDirectory, FakeClock, InterruptingDirectory, build_service


def _reasons(skipped: tuple[SkippedFile, ...]) -> dict[str, SkipReason]:
    return {item.display: item.reason for item in skipped}


def test_all_seven_tools_are_consolidated(tmp_path: Path) -> None:
    folder = samples.populate(tmp_path / "entrada")

    report = build_service().build(ReportOptions(input_dir=folder))

    assert [source.tool_id for source in report.sources] == [
        "recon.asn_explorer",
        "recon.atrox_recon",
        "recon.metadata_extractor",
        "network.network_mapper",
        "recon.port_inventory",
        "recon.tech_fingerprint",
        "recon.url_collector",
    ]
    assert status(report) == "ok"
    example = next(entry for entry in report.inventory.entries if entry.value == "example.com")
    assert example.kind is AssetKind.DOMAIN
    assert len(example.sources) == 3
    assert report.findings[0].severity is Severity.HIGH
    ranks = [finding.severity.rank for finding in report.findings]
    assert ranks == sorted(ranks, reverse=True)


def test_same_finding_from_two_files_is_merged(tmp_path: Path) -> None:
    folder = tmp_path / "entrada"
    folder.mkdir()
    samples.write_json(folder / "a.json", samples.port_inventory())
    samples.write_json(folder / "b.json", {**samples.port_inventory(), "finished_at": "2026-12-20T10:00:00+00:00"})

    report = build_service().build(ReportOptions(input_dir=folder))

    docker = next(finding for finding in report.findings if finding.asset == "127.0.0.1:2375/tcp")
    assert docker.sources == (1, 2)
    assert len(report.sources) == 2


def test_unusable_files_become_observations(tmp_path: Path) -> None:
    folder = tmp_path / "entrada"
    (folder / "sub" / "fundo" / "demais").mkdir(parents=True)
    samples.write_json(folder / "recon.json", samples.recon())
    samples.write_json(folder / "copia.json", samples.recon())
    samples.write_json(folder / "plano.json", samples.tech_fingerprint_plan())
    samples.write_json(folder / "outra.json", {"schema_version": 1, "tool": {"id": "recon.outra"}, "status": "ok"})
    samples.write_json(folder / "nova.json", {**samples.recon(), "schema_version": 9})
    (folder / "quebrado.json").write_text("{", encoding="utf-8")
    (folder / "notas.txt").write_text("não é JSON", encoding="utf-8")
    samples.write_json(folder / "sub" / "fundo" / "demais" / "longe.json", samples.recon())
    (folder / "link.json").symlink_to(folder / "recon.json")
    os.mkfifo(folder / "fila.json")

    report = build_service().build(ReportOptions(input_dir=folder, max_depth=1))

    assert [source.display for source in report.sources] == ["copia.json"]
    assert _reasons(report.skipped) == {
        "fila.json": SkipReason.SPECIAL,
        "link.json": SkipReason.SYMLINK,
        "sub/fundo": SkipReason.DEPTH,
        "nova.json": SkipReason.UNSUPPORTED_SCHEMA,
        "outra.json": SkipReason.UNKNOWN_TOOL,
        "plano.json": SkipReason.PLAN_ONLY,
        "quebrado.json": SkipReason.INVALID_JSON,
        "recon.json": SkipReason.DUPLICATE,
    }
    assert report.plan.other_files == 1
    assert status(report) == "ok"


def test_file_limit_marks_the_result_as_partial(tmp_path: Path) -> None:
    folder = samples.populate(tmp_path / "entrada")

    report = build_service().build(ReportOptions(input_dir=folder, max_files=2))

    assert len(report.sources) == 2
    assert sum(1 for item in report.skipped if item.reason is SkipReason.FILE_LIMIT) == 5
    assert status(report) == "partial"


def test_old_results_are_marked(tmp_path: Path) -> None:
    folder = tmp_path / "entrada"
    folder.mkdir()
    samples.write_json(folder / "velho.json", samples.recon(finished_at="2026-10-01T00:00:00+00:00"))
    samples.write_json(folder / "novo.json", samples.port_inventory())
    samples.write_json(folder / "sem-data.json", {**samples.url_collector(), "finished_at": None, "started_at": 3})

    report = build_service().build(ReportOptions(input_dir=folder, max_age_days=30))

    stale = {source.display: source.stale for source in report.sources}
    assert stale == {"novo.json": False, "sem-data.json": False, "velho.json": True}
    assert any("sem data de coleta" in note for note in report.notes)


def test_future_dates_are_reported(tmp_path: Path) -> None:
    folder = tmp_path / "entrada"
    folder.mkdir()
    samples.write_json(folder / "futuro.json", samples.recon(finished_at="2027-06-01T00:00:00+00:00"))

    report = build_service().build(ReportOptions(input_dir=folder))

    assert any("no futuro" in note for note in report.notes)


def test_large_files_are_skipped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = samples.populate(tmp_path / "entrada")
    monkeypatch.setattr("exposure_report.application.options.MAX_FILE_BYTES", 2_000)

    report = build_service().build(ReportOptions(input_dir=folder))

    assert _reasons(report.skipped)["atrox-recon.json"] is SkipReason.TOO_LARGE
    assert "port-inventory.json" in {source.display for source in report.sources}


def test_time_budget_stops_reading(tmp_path: Path) -> None:
    folder = samples.populate(tmp_path / "entrada")

    report = build_service(clock=FakeClock(step=100.0)).build(ReportOptions(input_dir=folder))

    assert report.budget_exhausted
    assert 0 < len(report.sources) < 7
    assert SkipReason.BUDGET in {item.reason for item in report.skipped}
    assert status(report) == "partial"


def test_interruption_keeps_what_was_read(tmp_path: Path) -> None:
    folder = samples.populate(tmp_path / "entrada")
    output = tmp_path / "saida"
    output.mkdir()

    report = build_service(InterruptingDirectory(after=2)).build(ReportOptions(input_dir=folder, output_dir=output))

    assert report.interrupted
    assert len(report.sources) == 2
    assert sum(1 for item in report.skipped if item.reason is SkipReason.INTERRUPTED) == 5
    assert status(report) == "interrupted"
    assert report.written is not None
    assert report.written.succeeded


def test_plan_never_reads_content(tmp_path: Path) -> None:
    folder = samples.populate(tmp_path / "entrada")
    directory = CountingDirectory()

    plan = build_service(directory).plan(ReportOptions(input_dir=folder))

    assert len(plan.files) == 7
    assert directory.reads == 0


def test_report_is_written_once_and_privately(tmp_path: Path) -> None:
    folder = samples.populate(tmp_path / "entrada")
    output = tmp_path / "saida"
    output.mkdir()
    service = build_service()

    first = service.build(ReportOptions(input_dir=folder, output_dir=output)).written
    second = service.build(ReportOptions(input_dir=folder, output_dir=output)).written

    assert first is not None
    assert second is not None
    assert first.path != second.path
    assert Path(first.path).name == "relatorio-exposicao-20261221-140000.md"
    assert Path(second.path).name == "relatorio-exposicao-20261221-140000-2.md"
    assert (Path(first.path).stat().st_mode & 0o777) == 0o600
    assert Path(first.path).read_text(encoding="utf-8").startswith("# Relatório de superfície de exposição\n")


def test_nothing_recognized_writes_no_report(tmp_path: Path) -> None:
    folder = tmp_path / "entrada"
    folder.mkdir()
    (folder / "x.json").write_text(json.dumps({"a": 1}), encoding="utf-8")
    output = tmp_path / "saida"
    output.mkdir()

    report = build_service().build(ReportOptions(input_dir=folder, output_dir=output))

    assert status(report) == "failed"
    assert report.written is not None
    assert not report.written.succeeded
    assert list(output.iterdir()) == []


def test_invalid_directories_are_refused(tmp_path: Path) -> None:
    folder = samples.populate(tmp_path / "entrada")
    link = tmp_path / "link"
    link.symlink_to(folder)
    service = build_service()

    with pytest.raises(InputDirectoryError):
        service.plan(ReportOptions(input_dir=tmp_path / "nada"))
    with pytest.raises(InputDirectoryError):
        service.plan(ReportOptions(input_dir=link))
    with pytest.raises(InputDirectoryError):
        service.plan(ReportOptions(input_dir=folder / "atrox-recon.json"))
    with pytest.raises(OutputDirectoryError):
        service.plan(ReportOptions(input_dir=folder, output_dir=link))
    with pytest.raises(OutputDirectoryError):
        service.plan(ReportOptions(input_dir=folder, output_dir=TOOL_ROOT / "tests"))


@pytest.mark.parametrize(
    "arguments",
    [
        {"max_files": 0},
        {"max_files": 501},
        {"max_depth": 11},
        {"max_age_days": 0},
        {"title": ""},
        {"title": "x" * 121},
        {"title": "linha\nnova"},
    ],
)
def test_options_are_validated(tmp_path: Path, arguments: dict[str, Any]) -> None:
    with pytest.raises(InvalidInputError):
        ReportOptions(input_dir=tmp_path, **arguments)


def test_total_bytes_limit_is_respected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = samples.populate(tmp_path / "entrada")
    monkeypatch.setattr("exposure_report.application.options.MAX_TOTAL_BYTES", 9_000)

    report = build_service().build(ReportOptions(input_dir=folder))

    assert sum(source.size for source in report.sources) <= 9_000
    assert SkipReason.TOTAL_LIMIT in {item.reason for item in report.skipped}
    assert status(report) == "partial"

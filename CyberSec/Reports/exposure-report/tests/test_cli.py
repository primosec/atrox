from __future__ import annotations

import io
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from exposure_report import TOOL_VERSION
from exposure_report.application.options import ReportOptions
from exposure_report.application.service import ExposureReportService
from exposure_report.cli.app import EXIT_FAILED, EXIT_INTERRUPTED, EXIT_INVALID, EXIT_OK, run
from exposure_report.rendering.atrox_result import MAX_VALUE_LENGTH, RESULT_FILE_VARIABLE, result_fields
from exposure_report.rendering.json_report import render_json
from exposure_report.rendering.markdown_report import render_markdown
from exposure_report.rendering.text_report import render_text
from tests import samples
from tests.fakes import CountingDirectory, InterruptingDirectory, build_service

TOOL_ROOT = Path(__file__).resolve().parent.parent
ONE_MIB = 1_024 * 1_024


def _run(
    argv: list[str],
    *,
    environment: dict[str, str] | None = None,
    factory: ExposureReportService | None = None,
) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    service = factory or build_service()
    code = run(
        argv,
        stdout=out,
        stderr=err,
        service_factory=lambda: service,
        environment=environment or {},
        handle_signals=False,
    )
    return code, out.getvalue(), err.getvalue()


def test_help_is_portuguese() -> None:
    code, out, _ = _run([])

    assert code == EXIT_OK
    assert out.startswith("Uso: exposure-report")
    assert "Nenhum tráfego de rede" in out
    assert "show program" not in out


def test_version() -> None:
    process = subprocess.run(
        [sys.executable, "-B", "main.py", "--version"], cwd=TOOL_ROOT, capture_output=True, text=True, check=False
    )

    assert process.returncode == EXIT_OK
    assert process.stdout.strip() == f"ATROX Exposure Report {TOOL_VERSION}"


def test_plan_lists_files_without_reading(tmp_path: Path) -> None:
    folder = samples.populate(tmp_path / "entrada")
    directory = CountingDirectory()

    code, out, _ = _run([f"--input-dir={folder}", "--plan"], factory=build_service(directory))

    assert code == EXIT_OK
    assert "Arquivos JSON a ler     7" in out
    assert "ler  atrox-recon.json" in out
    assert "nenhum: só leitura de arquivos JSON locais" in out
    assert directory.reads == 0


def test_plan_in_json(tmp_path: Path) -> None:
    folder = samples.populate(tmp_path / "entrada")
    output = tmp_path / "saida"
    output.mkdir()

    code, out, _ = _run([f"--input-dir={folder}", f"--output-dir={output}", "--plan", "--format=json"])

    document = json.loads(out)
    assert code == EXIT_OK
    assert set(document) == {"schema_version", "tool", "plan"}
    assert document["tool"]["id"] == "reports.exposure_report"
    assert document["plan"]["files_total"] == 7
    assert document["plan"]["traffic"] == "none"
    assert list(output.iterdir()) == []


def test_text_run_writes_the_markdown(tmp_path: Path) -> None:
    folder = samples.populate(tmp_path / "entrada")
    output = tmp_path / "saida"
    output.mkdir()

    code, out, _ = _run([f"--input-dir={folder}", f"--output-dir={output}", "--title=Cliente X"])

    written = list(output.iterdir())
    assert code == EXIT_OK
    assert "Fontes reconhecidas     7" in out
    assert "Relatório Markdown" in out
    assert len(written) == 1
    markdown = written[0].read_text(encoding="utf-8")
    for heading in (
        "# Cliente X",
        "## 1. Sumário executivo",
        "## 2. Escopo e fontes",
        "## 3. Inventário de ativos",
        "## 4. Achados por severidade",
        "## 5. Seção por ferramenta",
        "## 6. Limitações",
        "## 7. Metodologia",
    ):
        assert heading in markdown


def test_json_run_and_minimum_severity(tmp_path: Path) -> None:
    folder = samples.populate(tmp_path / "entrada")

    code, out, _ = _run([f"--input-dir={folder}", "--format=json", "--min-severity=high"])

    document = json.loads(out)
    assert code == EXIT_OK
    assert document["status"] == "ok"
    assert {finding["severity"] for finding in document["findings"]} == {"high"}
    assert document["counts"]["findings_below_min_severity"] > 0
    assert document["counts"]["sources"] == 7
    assert document["report"] is None


def test_nothing_recognized_exits_with_one(tmp_path: Path) -> None:
    (tmp_path / "a.json").write_text("[]", encoding="utf-8")

    code, out, _ = _run([f"--input-dir={tmp_path}"])

    assert code == EXIT_FAILED
    assert "nenhuma fonte reconhecida" in out


def test_invalid_input_exits_with_two(tmp_path: Path) -> None:
    code, _, err = _run([f"--input-dir={tmp_path / 'nada'}"])
    assert code == EXIT_INVALID
    assert "Pasta de entrada inacessível" in err

    code, _, err = _run([f"--input-dir={tmp_path}", f"--output-dir={TOOL_ROOT}"])
    assert code == EXIT_INVALID
    assert "pasta da ferramenta" in err

    code, _, err = _run([f"--input-dir={tmp_path}", "--title=a\tb"])
    assert code == EXIT_INVALID
    assert "título" in err


def test_interruption_exits_with_three(tmp_path: Path) -> None:
    folder = samples.populate(tmp_path / "entrada")

    code, out, _ = _run([f"--input-dir={folder}", "--format=json"], factory=build_service(InterruptingDirectory(1)))

    assert code == EXIT_INTERRUPTED
    assert json.loads(out)["status"] == "interrupted"


def test_result_file_is_private(tmp_path: Path) -> None:
    folder = samples.populate(tmp_path / "entrada")
    result = tmp_path / "resultado.json"

    code, _, _ = _run([f"--input-dir={folder}"], environment={RESULT_FILE_VARIABLE: str(result)})

    fields = json.loads(result.read_text(encoding="utf-8"))
    assert code == EXIT_OK
    assert stat.S_IMODE(result.stat().st_mode) == 0o600
    assert fields["Fontes reconhecidas"] == 7
    assert fields["Tráfego"] == "nenhum"
    assert "Principais achados" in fields
    assert len(fields) <= 50
    assert all(len(name) <= 64 for name in fields)


def test_result_file_does_not_follow_symlinks(tmp_path: Path) -> None:
    folder = samples.populate(tmp_path / "entrada")
    target = tmp_path / "alvo.json"
    target.write_text("original", encoding="utf-8")
    link = tmp_path / "link.json"
    link.symlink_to(target)

    code, _, err = _run([f"--input-dir={folder}"], environment={RESULT_FILE_VARIABLE: str(link)})

    assert code == EXIT_OK
    assert "Aviso: não foi possível gravar o resultado estruturado" in err
    assert target.read_text(encoding="utf-8") == "original"


def test_entrypoint_runs_as_a_process(tmp_path: Path) -> None:
    folder = samples.populate(tmp_path / "entrada")

    process = subprocess.run(
        [sys.executable, "-B", "main.py", f"--input-dir={folder}", "--format=json"],
        cwd=TOOL_ROOT,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )

    assert process.returncode == EXIT_OK
    assert json.loads(process.stdout)["counts"]["sources"] == 7


def _noisy_folder(folder: Path) -> Path:
    folder.mkdir()
    long_text = ("<b>x</b>|*_`[a](http://e.x)" * 40)[:900]
    for index in range(40):
        document = samples.url_collector()
        document["interesting"] = [
            {"url": f"https://example.com/{index}/{position}/{long_text}", "reasons": ["backup", "admin"]}
            for position in range(200)
        ]
        document["hosts"] = [{"host": f"h{index}-{position}.example.com", "urls": 1} for position in range(200)]
        samples.write_json(folder / f"urls-{index:02}.json", document)
    return folder


def test_worst_case_output_fits_the_atrox_limits(tmp_path: Path) -> None:
    folder = _noisy_folder(tmp_path / "entrada")
    output = tmp_path / "saida"
    output.mkdir()
    service = build_service()

    report = service.build(ReportOptions(input_dir=folder, output_dir=output))

    assert len(report.findings) == 2_000
    assert report.omitted_findings > 0
    assert report.inventory.omitted > 0
    assert len(render_json(report).encode()) < ONE_MIB
    assert len(render_text(report).encode()) < ONE_MIB
    markdown = render_markdown(report)
    assert len(markdown.encode()) <= report.plan.limits.max_report_bytes
    fields = result_fields(report)
    assert len(json.dumps(fields, ensure_ascii=False).encode()) < 64 * 1_024
    assert all(len(value) <= MAX_VALUE_LENGTH for value in fields.values() if isinstance(value, str))


def test_markdown_is_cut_at_the_size_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = _noisy_folder(tmp_path / "entrada")
    monkeypatch.setattr("exposure_report.application.options.MAX_REPORT_BYTES", 64 * 1_024)

    report = build_service().build(ReportOptions(input_dir=folder))
    markdown = render_markdown(report)

    assert len(markdown.encode()) <= 64 * 1_024
    assert "Use a saída JSON ou filtre por severidade." in markdown
    assert markdown.rstrip().endswith("- Tráfego de rede: nenhum.")
    assert "## 6. Limitações" in markdown

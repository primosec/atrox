from __future__ import annotations

import io
import json
import os
import signal
import stat
import sys
from pathlib import Path

import pytest

from tests.fakes import PROTECTED_ROOT, FakeArchive, build_service, write_input
from url_collector import TOOL_VERSION
from url_collector.application.options import CollectionOptions
from url_collector.application.service import CollectorService
from url_collector.cli.app import EXIT_FAILED, EXIT_INTERRUPTED, EXIT_INVALID, EXIT_OK, run
from url_collector.composition import create_collector_service
from url_collector.domain.errors import NetworkError
from url_collector.reports.atrox_result import MAX_VALUE_LENGTH, RESULT_FILE_VARIABLE, result_fields, write_result_file
from url_collector.reports.json_report import render_json
from url_collector.reports.text_report import render_text

SAMPLE = """
<a href="https://example.com/admin/login.php?next=/&amp;password=Segredo123">entrar</a>
https://example.com/api/v1/users?id=7
https://example.com/.git/config
https://user:SenhaEmbutida@example.com/backup.zip
https://example.com/q?%1b[31mnome=1
https://outro.test/
"""
ATROX_OUTPUT_LIMIT = 1_048_576
ATROX_RESULT_LIMIT = 65_536


def _run(
    argv: list[str],
    archive: FakeArchive | None = None,
    environment: dict[str, str] | None = None,
    *,
    handle_signals: bool = False,
) -> tuple[int, str, str, FakeArchive]:
    chosen = archive or FakeArchive()
    out, err = io.StringIO(), io.StringIO()

    def factory() -> CollectorService:
        return build_service(chosen)

    code = run(
        argv,
        stdout=out,
        stderr=err,
        service_factory=factory,
        environment=environment or {},
        handle_signals=handle_signals,
    )
    return code, out.getvalue(), err.getvalue(), chosen


def test_help_is_portuguese() -> None:
    code, out, _, archive = _run([])

    assert code == EXIT_OK
    assert out.startswith("Uso: url-collector")
    assert "Fontes (pelo menos uma)" in out
    assert "show program" not in out
    assert archive.calls == []


def test_version() -> None:
    with pytest.raises(SystemExit) as caught:
        _run(["--version"])
    assert caught.value.code == 0


def test_plan_never_reads_nor_queries(tmp_path: Path) -> None:
    path = write_input(tmp_path, SAMPLE)

    code, out, _, archive = _run([f"--input={path}", "--domain=example.com", "--wayback", "--plan"])

    assert code == EXIT_OK
    assert "web.archive.org/cdx/search/cdx?url=example.com" in out
    assert "passivo" in out
    assert archive.calls == []


def test_plan_in_json(tmp_path: Path) -> None:
    code, out, _, _ = _run([f"--input={write_input(tmp_path, '')}", "--plan", "--format=json"])

    document = json.loads(out)
    assert code == EXIT_OK
    assert document["schema_version"] == 1
    assert document["plan"]["traffic"] == "none"
    assert document["scope"] == {"domain": None, "include_subdomains": False}


def test_text_report(tmp_path: Path) -> None:
    code, out, _, _ = _run([f"--input={write_input(tmp_path, SAMPLE)}", "--domain=example.com"])

    assert code == EXIT_OK
    assert "URLs únicas".ljust(24) + "5" in out
    assert "https://example.com/admin/login.php?next=/&password=***  [painel administrativo, login" in out
    assert "https://example.com/.git/config  [controle de versão exposto]" in out
    assert "password  (sensível, valor oculto)" in out
    assert "\\x1b[31mnome" in out
    assert "credenciais foram removidas" in out
    assert "Segredo123" not in out
    assert "SenhaEmbutida" not in out
    assert "\x1b" not in out


def test_json_report(tmp_path: Path) -> None:
    code, out, _, _ = _run([f"--input={write_input(tmp_path, SAMPLE)}", "--domain=example.com", "--format=json"])

    document = json.loads(out)
    assert code == EXIT_OK
    assert document["schema_version"] == 1
    assert document["tool"] == {"id": "recon.url_collector", "version": TOOL_VERSION}
    assert document["status"] == "ok"
    assert document["counts"]["unique"] == 5
    assert document["counts"]["out_of_scope"] == 1
    assert document["counts"]["credentials_removed"] == 1
    assert document["sensitive_parameters"] == [{"name": "password", "count": 1}]
    assert {"url": "https://example.com/.git/config", "category": "pages", "reasons": ["version_control"]} in document[
        "interesting"
    ]
    assert document["unlisted_urls"] == 0
    assert "Segredo123" not in out
    assert "SenhaEmbutida" not in out


def test_export_from_the_command_line(tmp_path: Path) -> None:
    export_dir = tmp_path / "saida"
    export_dir.mkdir()

    code, out, _, _ = _run(
        [f"--input={write_input(tmp_path, SAMPLE)}", "--domain=example.com", f"--export-dir={export_dir}"]
    )

    exported = next(export_dir.glob("urls-example.com-*.txt"))
    assert code == EXIT_OK
    assert str(exported) in out
    assert len(exported.read_text(encoding="utf-8").splitlines()) == 5
    assert "Segredo123" not in exported.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "argv",
    [
        ["--wayback"],
        ["--input=/caminho/que/nao/existe.txt"],
        ["--input=/tmp", "--domain=example.com"],
        ["--domain=example.com", "--wayback", f"--export-dir={PROTECTED_ROOT}"],
        ["--domain=https://example.com", "--wayback"],
        ["--subdomains", "--input=/tmp/x"],
        ["--format=json"],
    ],
)
def test_invalid_input(argv: list[str]) -> None:
    code, _, err, archive = _run(argv)

    assert code == EXIT_INVALID
    assert err.startswith("Erro: ")
    assert archive.calls == []


@pytest.mark.parametrize("argv", [["--way", "--domain=example.com"], ["--wayback-limit=0"], ["--input"]])
def test_argument_errors_exit_with_two(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as caught:
        _run(argv)
    assert caught.value.code == EXIT_INVALID


def test_nothing_found_exits_with_one(tmp_path: Path) -> None:
    code, out, _, _ = _run([f"--input={write_input(tmp_path, 'sem links')}", "--domain=example.com"])

    assert code == EXIT_FAILED
    assert "nenhuma URL obtida" in out


def test_archive_failure_is_partial(tmp_path: Path) -> None:
    archive = FakeArchive(error=NetworkError("web.archive.org respondeu HTTP 503"))

    code, out, _, _ = _run(
        [f"--input={write_input(tmp_path, SAMPLE)}", "--domain=example.com", "--wayback", "--format=json"], archive
    )

    document = json.loads(out)
    assert code == EXIT_OK
    assert document["status"] == "partial"
    assert document["sources"][1]["status"] == "failed"


@pytest.mark.skipif(sys.platform == "win32", reason="SIGTERM do POSIX")
def test_sigterm_delivers_partial_result(tmp_path: Path) -> None:
    archive = FakeArchive(on_collect=lambda: os.kill(os.getpid(), signal.SIGTERM))
    previous = signal.getsignal(signal.SIGTERM)

    code, out, _, _ = _run(
        [f"--input={write_input(tmp_path, SAMPLE)}", "--domain=example.com", "--wayback", "--format=json"],
        archive,
        handle_signals=True,
    )

    document = json.loads(out)
    assert code == EXIT_INTERRUPTED
    assert document["status"] == "interrupted"
    assert document["counts"]["unique"] == 5
    assert signal.getsignal(signal.SIGTERM) == previous


def test_result_file_is_private_and_masked(tmp_path: Path) -> None:
    path = tmp_path / "resultado.json"

    _run(
        [f"--input={write_input(tmp_path, SAMPLE)}", "--domain=example.com"],
        environment={RESULT_FILE_VARIABLE: str(path)},
    )

    fields = json.loads(path.read_text(encoding="utf-8"))
    assert fields["URLs únicas"] == 5
    assert fields["Escopo"] == "somente example.com"
    assert fields["Tráfego"] == "nenhum, só leitura do arquivo local"
    assert fields["Parâmetros sensíveis (valores ocultos)"] == "password (1)"
    assert "Segredo123" not in path.read_text(encoding="utf-8")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


@pytest.mark.skipif(sys.platform == "win32", reason="links simbólicos do POSIX")
def test_result_file_does_not_follow_symlinks(tmp_path: Path) -> None:
    secret = tmp_path / "segredo"
    secret.write_text("intacto", encoding="utf-8")
    link = tmp_path / "link"
    link.symlink_to(secret)

    code, _, err, _ = _run(
        [f"--input={write_input(tmp_path, SAMPLE)}", "--domain=example.com"],
        environment={RESULT_FILE_VARIABLE: str(link)},
    )

    assert code == EXIT_OK
    assert "Aviso" in err
    assert secret.read_text(encoding="utf-8") == "intacto"


def test_real_composition_reads_files_without_network(tmp_path: Path) -> None:
    out, err = io.StringIO(), io.StringIO()

    code = run(
        [f"--input={write_input(tmp_path, SAMPLE)}", "--domain=example.com", "--format=json"],
        stdout=out,
        stderr=err,
        service_factory=create_collector_service,
        environment={},
        handle_signals=False,
    )

    assert code == EXIT_OK
    assert json.loads(out.getvalue())["counts"]["unique"] == 5


def test_worst_case_output_fits_the_atrox_limits(tmp_path: Path) -> None:
    label = "a" * 60
    names = "&".join(f"{'p' * 55}{index:03d}_token=VALORSECRETO" for index in range(5))
    lines = [
        f"https://h{index}.{label}.{label}.{label}.example.com/admin/{'b' * 1_300}?{names}{index}"
        for index in range(7_500)
    ]
    path = write_input(tmp_path, "\n".join(lines))
    result = build_service().collect(CollectionOptions(input_path=path, domain="example.com", include_subdomains=True))

    assert len(result.organization.entries) > 6_000
    assert len(render_text(result).encode()) < ATROX_OUTPUT_LIMIT
    assert len(render_json(result).encode()) < ATROX_OUTPUT_LIMIT
    fields = result_fields(result)
    assert len(fields) <= 50
    assert all(len(name) <= 64 for name in fields)
    assert all(len(str(value)) <= MAX_VALUE_LENGTH for value in fields.values())
    write_result_file(result, tmp_path / "r.json")
    assert (tmp_path / "r.json").stat().st_size < ATROX_RESULT_LIMIT
    document = json.loads(render_json(result))
    assert document["unlisted_urls"] > 0
    assert "VALORSECRETO" not in render_json(result)

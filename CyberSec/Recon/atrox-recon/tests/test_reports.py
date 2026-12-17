from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from atrox_recon.application.options import ReconOptions
from atrox_recon.domain.dns import RecordType
from atrox_recon.domain.errors import ConfigurationError
from atrox_recon.domain.result import ReconResult
from atrox_recon.reports.formats import ALL_FORMATS, ReportFormat
from atrox_recon.reports.html_report import render_html
from atrox_recon.reports.json_report import render_json
from atrox_recon.reports.serialization import to_plain
from atrox_recon.reports.text_report import render_text
from atrox_recon.reports.writer import ReportWriter, default_report_directory, report_stem
from tests.fakes import populated_resolver
from tests.test_service_api import full_service

INJECTION = "<script>alert(1)</script>"


@pytest.fixture
def result() -> ReconResult:
    resolver = populated_resolver()
    resolver.add("example.com", RecordType.TXT, "v=spf1 -all", INJECTION)
    options = ReconOptions(tls=True, http=True, subdomains=("www.example.com",))
    return full_service(resolver=resolver).analyze_domain("example.com", options)


def test_json_report_is_complete_and_parseable(result: ReconResult) -> None:
    document = json.loads(render_json(result))

    assert document["schema_version"] == 1
    assert document["tool"]["id"] == "recon.atrox_recon"
    assert document["target"] == {"kind": "domain", "value": "example.com", "display": "example.com"}
    assert document["status"] == "ok"
    assert set(document["data"]) == {"domain", "dns", "rdap", "ip", "subdomains", "tls", "http"}
    assert document["data"]["rdap"]["registrar_iana_id"] == "376"
    assert document["data"]["tls"]["certificate"]["not_after"].startswith("2027-")
    assert {module["module"] for module in document["modules"]} >= {"dns", "rdap", "ip", "tls", "http"}
    assert document["summary"][0].startswith("Alvo example.com")
    assert document["sources"]
    assert document["plan"]


def test_text_report_contains_all_sections(result: ReconResult) -> None:
    text = render_text(result)

    for title in (
        "Identificação",
        "Resumo técnico",
        "Módulos",
        "Alertas",
        "Domínio",
        "Registros DNS",
        "Registro do domínio (RDAP)",
        "Endereços IP e ASN",
        "Certificado e TLS",
        "Cabeçalhos HTTP",
        "Subdomínios",
        "Erros e consultas inconclusivas",
        "Fontes consultadas",
        "Consultas planejadas",
    ):
        assert f"\n{title}\n" in text
    assert "AS15133 EDGECAST, US" in text
    assert "[MÉDIO]" in text


def test_html_report_escapes_untrusted_data(result: ReconResult) -> None:
    html = render_html(result)

    assert INJECTION not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "Content-Security-Policy" in html
    assert "<script" not in html.lower()
    assert html.startswith("<!DOCTYPE html>")


def test_writer_creates_private_files(tmp_path: Path, result: ReconResult) -> None:
    directory = tmp_path / "relatorios"
    writer = ReportWriter(directory, unique_suffix=lambda: "abc123")

    paths = writer.write(result, [*ALL_FORMATS, ReportFormat.JSON])

    assert [path.suffix for path in paths] == [".json", ".txt", ".html"]
    assert paths[0].name == "recon-example.com-20261217T120000Z-abc123.json"
    if os.name == "posix":
        assert stat.S_IMODE(directory.stat().st_mode) == 0o700
        assert all(stat.S_IMODE(path.stat().st_mode) == 0o600 for path in paths)
    assert json.loads(paths[0].read_text(encoding="utf-8"))["status"] == "ok"


def test_writer_never_overwrites(tmp_path: Path, result: ReconResult) -> None:
    writer = ReportWriter(tmp_path, unique_suffix=lambda: "fixo")
    writer.write(result, [ReportFormat.TXT])

    with pytest.raises(FileExistsError):
        writer.write(result, [ReportFormat.TXT])


def test_writer_refuses_symlinked_directory(tmp_path: Path, result: ReconResult) -> None:
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real)

    with pytest.raises(ConfigurationError):
        ReportWriter(link).write(result, [ReportFormat.TXT])


def test_report_stem_is_filesystem_safe(result: ReconResult) -> None:
    stem = report_stem(result, "x")

    assert stem.startswith("recon-example.com-")
    assert "/" not in stem


def test_default_report_directory() -> None:
    home = Path("/home/teste")

    assert default_report_directory({}, home, "posix") == home / ".local/share/atrox-recon/reports"
    assert default_report_directory({"XDG_DATA_HOME": "/dados"}, home, "posix") == Path("/dados/atrox-recon/reports")
    assert default_report_directory({"XDG_DATA_HOME": "relativo"}, home, "posix") == (
        home / ".local/share/atrox-recon/reports"
    )
    assert default_report_directory({}, home, "nt") == home / "AppData/Local/atrox-recon/reports"


def test_to_plain_converts_nested_values(result: ReconResult) -> None:
    plain = to_plain(result.target)

    assert plain == {"kind": "domain", "value": "example.com", "display": "example.com"}
    assert to_plain({"a": (1, 2)}) == {"a": [1, 2]}

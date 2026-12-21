from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from tech_fingerprint import TOOL_VERSION
from tech_fingerprint.domain.errors import NetworkError
from tech_fingerprint.domain.result import FingerprintResult
from tech_fingerprint.reports.atrox_result import MAX_VALUE_LENGTH, result_fields, write_result_file
from tech_fingerprint.reports.json_report import result_document
from tech_fingerprint.reports.text_report import render_text
from tests.fakes import FakeFetcher, build_service, make_page

WORDPRESS = (
    '<meta name="generator" content="WordPress 6.4.2"><script src="/wp-includes/js/jquery/jquery.min.js"></script>'
)


def _result() -> FingerprintResult:
    page = make_page(
        headers=[("Server", "nginx/1.25.3"), ("X-Powered-By", "PHP/8.2.12"), ("X-Generator", "Interno 1")],
        body=WORDPRESS,
        notes=("Corpo analisado parcialmente: limite de 512 KiB",),
    )
    return build_service(FakeFetcher(page)).fingerprint("example.com")


def _failed() -> FingerprintResult:
    return build_service(FakeFetcher(error=NetworkError("Tempo esgotado na comunicação com example.com"))).fingerprint(
        "example.com"
    )


def test_text_report_sections() -> None:
    text = render_text(_result())

    assert "Status HTTP       200 OK" in text
    assert "CMS: WordPress 6.4.2 (confiança alta, 100%)" in text
    assert "meta tag generator: WordPress 6.4.2" in text
    assert "Versões expostas" in text
    assert "nginx 1.25.3 (via cabeçalho)" in text
    assert "cabeçalho x-generator: Interno 1" in text
    assert "Corpo analisado parcialmente" in text


def test_text_report_for_failure() -> None:
    text = render_text(_failed())

    assert "Não foi possível obter a página" in text
    assert "Erro: Tempo esgotado na comunicação com example.com" in text


def test_json_document_structure() -> None:
    document = result_document(_result())

    assert document["schema_version"] == 1
    assert document["status"] == "ok"
    assert document["tool"] == {"id": "recon.tech_fingerprint", "version": TOOL_VERSION}
    wordpress = next(item for item in document["technologies"] if item["name"] == "WordPress")
    assert wordpress["version"] == "6.4.2"
    assert wordpress["version_source"] == "meta"
    assert wordpress["category_label"] == "CMS"
    assert document["unidentified_declarations"] == [{"source": "header", "key": "x-generator", "value": "Interno 1"}]
    json.dumps(document)


def test_json_document_for_failure() -> None:
    document = result_document(_failed())

    assert document["status"] == "failed"
    assert document["response"] is None
    assert document["errors"] == ["Tempo esgotado na comunicação com example.com"]


def test_atrox_fields_follow_the_contract() -> None:
    fields = result_fields(_result())

    assert list(fields)[:4] == ["Alvo", "URL final", "Status HTTP", "Tecnologias identificadas"]
    assert fields["CMS"] == "WordPress 6.4.2"
    assert fields["Servidor web"] == "nginx 1.25.3"
    assert "PHP 8.2.12" in str(fields["Versões expostas"])
    assert len(fields) <= 50
    assert all(len(name) <= 64 for name in fields)
    assert all(len(str(value)) <= MAX_VALUE_LENGTH for value in fields.values())


def test_atrox_fields_for_failure() -> None:
    assert result_fields(_failed()) == {
        "Alvo": "https://example.com/",
        "Situação": "página não obtida",
        "Erro": "Tempo esgotado na comunicação com example.com",
    }


def test_atrox_long_values_are_limited() -> None:
    page = make_page(headers=[("Server", "X" * 900), ("X-Generator", "Y" * 900), ("X-Powered-By", "Z" * 900)])
    fields = result_fields(build_service(FakeFetcher(page)).fingerprint("example.com"))

    assert all(len(str(value)) <= MAX_VALUE_LENGTH for value in fields.values())


def test_result_file_is_private_json(tmp_path: Path) -> None:
    destination = tmp_path / "resultado.json"

    write_result_file(_result(), destination)

    assert json.loads(destination.read_text(encoding="utf-8"))["CMS"] == "WordPress 6.4.2"
    assert stat.S_IMODE(destination.stat().st_mode) == 0o600


@pytest.mark.skipif(not hasattr(os, "O_NOFOLLOW"), reason="O_NOFOLLOW indisponível")
def test_result_file_refuses_symlink(tmp_path: Path) -> None:
    secret = tmp_path / "segredo.txt"
    secret.write_text("nao sobrescrever", encoding="utf-8")
    link = tmp_path / "resultado.json"
    link.symlink_to(secret)

    with pytest.raises(OSError):
        write_result_file(_result(), link)
    assert secret.read_text(encoding="utf-8") == "nao sobrescrever"

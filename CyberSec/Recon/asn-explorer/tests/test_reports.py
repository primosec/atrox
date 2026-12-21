from __future__ import annotations

import json
import os
import stat
from dataclasses import replace
from pathlib import Path

import pytest

from asn_explorer import TOOL_ID, TOOL_VERSION
from asn_explorer.application.options import ExplorerOptions
from asn_explorer.domain.errors import NetworkError
from asn_explorer.domain.result import ExplorationResult, Section
from asn_explorer.domain.routing import IpOrigin, NeighbourPosition
from asn_explorer.reports.atrox_result import MAX_VALUE_LENGTH, result_fields, write_result_file
from asn_explorer.reports.json_report import render_json, render_plan_json, result_document
from asn_explorer.reports.text_report import LABEL_WIDTH, render_plan, render_text
from tests.fakes import FakeRegistry, FakeRouting, build_service, make_neighbours, make_prefixes

LIMITS = {"max_prefixes": 2, "max_neighbours": 1}


def _row(label: str, value: str) -> str:
    return f"{label:<{LABEL_WIDTH}}{value}"


def _result(
    routing: FakeRouting | None = None, registry: FakeRegistry | None = None, target: str = "AS13335"
) -> ExplorationResult:
    return build_service(registry, routing).explore(target)


def _rich_routing() -> FakeRouting:
    return FakeRouting(
        prefixes_result=make_prefixes("192.0.2.0/24", "198.51.100.0/25", "2001:db8::/32", withdrawn=["203.0.113.0/24"]),
        neighbours_result=make_neighbours(
            (64_500 + 100_000, NeighbourPosition.LEFT, 1_200), (3356, NeighbourPosition.RIGHT, 10)
        ),
    )


def test_text_report_shows_every_section() -> None:
    text = render_text(_result(_rich_routing()), **LIMITS)

    for fragment in (
        "Registro (RDAP)",
        _row("Organização", "Example Networks, Inc."),
        _row("Contato de abuso", "abuse@example.net"),
        _row("Anunciado no BGP", "sim"),
        "Prefixos anunciados (4)",
        "3 IPv4, 1 IPv6",
        "640 endereços IPv4, 65.536 blocos IPv6 /48",
        _row("Retirados no período", "1"),
        "... mais 2 (use --max-prefixes ou --format=json)",
        "Vizinhos BGP (2)",
        "AS164500      à esquerda (provável trânsito ou par); força 1.200",
        "... mais 1 (use --max-neighbours ou --format=json)",
        "Fontes",
        "o alvo não é contatado",
    ):
        assert fragment in text


def test_text_report_marks_withdrawn_prefix_when_listed() -> None:
    text = render_text(_result(_rich_routing()), max_prefixes=10, max_neighbours=0)

    assert "203.0.113.0/24 (retirado no período)" in text
    assert "AS3356" not in text


def test_text_report_for_ip_and_errors() -> None:
    routing = FakeRouting(
        origin_result=IpOrigin("1.1.1.1", "1.1.1.0/24", (13335, 164500)),
        errors={Section.NEIGHBOURS: NetworkError("HTTP 503")},
    )

    text = render_text(_result(routing, target="1.1.1.1"), **LIMITS)

    assert _row("Prefixo do IP", "1.1.1.0/24") in text
    assert _row("ASN de origem", "AS13335, AS164500") in text
    assert "Erro em Vizinhos BGP: HTTP 503" in text
    assert "MOAS" in text


def test_text_report_of_registry_only() -> None:
    result = build_service().explore("AS13335", ExplorerOptions(include_routing=False))

    text = render_text(result, **LIMITS)

    assert "Roteamento não consultado (--registry-only)" in text
    assert "Prefixos anunciados" not in text


def test_plan_renderers() -> None:
    service = build_service()
    target_plan = service.plan("AS13335")

    text = render_plan(service.explore("AS13335").target, target_plan)
    document = json.loads(render_plan_json(service.explore("AS13335").target, target_plan))

    assert "Consultas planejadas:" in text
    assert document["target"] == {"kind": "asn", "value": "AS13335", "asn": 13335, "address": None}
    assert len(document["plan"]) == 5
    assert document["tool"] == {"id": "recon.asn_explorer", "version": TOOL_VERSION}


def test_json_document_structure() -> None:
    document = json.loads(render_json(_result(_rich_routing()), **LIMITS))

    assert document["schema_version"] == 1
    assert document["tool"] == {"id": TOOL_ID, "version": TOOL_VERSION}
    assert document["status"] == "ok"
    assert document["asn"] == 13335
    assert document["registry"]["organization"] == "Example Networks, Inc."
    assert document["registry"]["asn_range"] == [13335, 13335]
    assert document["registry"]["registered_at"] == "2010-07-14T22:35:00+00:00"
    assert document["prefixes"]["total"] == 4
    assert document["prefixes"]["withdrawn"] == 1
    assert len(document["prefixes"]["listed"]) == 2
    assert document["neighbours"]["counts"] == {"left": 1, "right": 1, "uncertain": 0}
    assert document["neighbours"]["listed"][0]["asn"] == 164500
    assert document["errors"] == []


def test_json_status_partial_and_failed() -> None:
    partial = _result(FakeRouting(errors={Section.PREFIXES: NetworkError("x")}))
    failed = _result(
        FakeRouting(errors={section: NetworkError("x") for section in Section}),
        FakeRegistry(error=NetworkError("x")),
    )

    assert result_document(partial, **LIMITS)["status"] == "partial"
    assert result_document(partial, **LIMITS)["prefixes"] is None
    assert result_document(failed, **LIMITS)["status"] == "failed"


def test_atrox_fields_summarize_the_result() -> None:
    fields = result_fields(_result(_rich_routing()), **LIMITS)

    assert fields["Alvo"] == "AS13335"
    assert fields["ASN"] == "AS13335"
    assert fields["Organização"] == "Example Networks, Inc."
    assert fields["Anunciado no BGP"] == "sim"
    assert fields["Prefixos anunciados"] == "3 IPv4, 1 IPv6"
    assert fields["Prefixos"] == "192.0.2.0/24, 198.51.100.0/25"
    assert fields["Principais vizinhos"] == "AS164500 (esquerda)"
    assert fields["Retirados no período"] == 1
    assert "Erros" not in fields
    assert len(fields) <= 50


def test_atrox_fields_on_failure() -> None:
    result = _result(
        FakeRouting(errors={section: NetworkError("sem rede") for section in Section}),
        FakeRegistry(error=NetworkError("sem rede")),
    )

    fields = result_fields(result, **LIMITS)

    assert fields["Situação"] == "nenhum dado obtido"
    assert str(fields["Erros"]).startswith("Registro (RDAP): sem rede")


def test_atrox_values_are_limited() -> None:
    registry = FakeRegistry(record=replace(FakeRegistry().autnum(13335, timeout=1), description="x" * 5_000))

    fields = result_fields(_result(registry=registry), **LIMITS)

    assert len(str(fields["Descrição do registro"])) == MAX_VALUE_LENGTH
    assert str(fields["Descrição do registro"]).endswith("...")


def test_result_file_is_private_json(tmp_path: Path) -> None:
    path = tmp_path / "resultado.json"

    write_result_file(_result(), path, **LIMITS)

    assert json.loads(path.read_text(encoding="utf-8"))["ASN"] == "AS13335"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


@pytest.mark.skipif(not hasattr(os, "O_NOFOLLOW"), reason="O_NOFOLLOW indisponível")
def test_result_file_does_not_follow_symlinks(tmp_path: Path) -> None:
    secret = tmp_path / "segredo.txt"
    secret.write_text("intacto", encoding="utf-8")
    link = tmp_path / "resultado.json"
    link.symlink_to(secret)

    with pytest.raises(OSError):
        write_result_file(_result(), link, **LIMITS)
    assert secret.read_text(encoding="utf-8") == "intacto"

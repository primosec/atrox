from __future__ import annotations

import tomllib
from pathlib import Path, PurePosixPath

import pytest

from atrox.application.dto import ScaffoldRequest
from atrox.application.services.tool_scaffold_service import DEFAULT_DESCRIPTION
from atrox.domain.entities import MANIFEST_FILE_NAME
from atrox.domain.errors import DomainValidationError, DuplicateEntityError, NotAuthenticatedError
from atrox.domain.value_objects import AuditEventType, RiskLevel, ToolIdentifier
from tests.fakes import ServiceGraph, make_tool

ROOT = Path("/lab/CyberSec")
OTHER_ROOT = Path("/lab/Outros")


def monitor(app: ServiceGraph, *roots: Path) -> None:
    for root in roots:
        app.scanner.add_directory(root)


def test_creates_tool_in_the_single_monitored_directory(app: ServiceGraph) -> None:
    monitor(app, ROOT)

    report = app.scaffold.create(ScaffoldRequest(category="forensics", name="hash_identifier"))

    assert report.location == ROOT / "Forensics" / "hash_identifier"
    assert report.root == ROOT
    assert report.root_monitored is True
    assert report.risk_level is RiskLevel.LOW
    assert report.blueprint.suggested_profile == "host-safe"
    assert report.blueprint.display_name == "Hash Identifier"
    assert PurePosixPath(MANIFEST_FILE_NAME) in report.files
    assert report.location in app.infra.scaffold_writer.written


def test_records_audit_event_with_identifier_and_path(app: ServiceGraph) -> None:
    monitor(app, ROOT)

    app.scaffold.create(ScaffoldRequest(category="forensics", name="hash_identifier"))

    event = next(event for event in app.audit.recent() if event.event_type is AuditEventType.TOOL_SCAFFOLDED)
    assert event.details["tool_id"] == "forensics.hash_identifier"
    assert event.details["path"] == str(ROOT / "Forensics" / "hash_identifier")


def test_uses_explicit_root_and_reports_it_is_not_monitored(app: ServiceGraph) -> None:
    monitor(app, ROOT)

    report = app.scaffold.create(ScaffoldRequest(category="recon", name="dns_probe", root=OTHER_ROOT))

    assert report.location == OTHER_ROOT / "Recon" / "dns_probe"
    assert report.root_monitored is False
    assert report.risk_level is RiskLevel.MEDIUM


def test_synonym_category_is_resolved_and_existing_folder_reused(app: ServiceGraph) -> None:
    monitor(app, ROOT)
    app.infra.scaffold_writer.folders[ROOT] = ["DFIR", "Recon"]

    report = app.scaffold.create(ScaffoldRequest(category="forense", name="timeline"))

    assert report.blueprint.category == "forensics"
    assert report.location == ROOT / "DFIR" / "timeline"


def test_malware_tool_is_critical_and_suggests_disposable_vm(app: ServiceGraph) -> None:
    monitor(app, ROOT)

    report = app.scaffold.create(ScaffoldRequest(category="malware", name="unpacker"))

    manifest = tomllib.loads(app.infra.scaffold_writer.content(report.location, MANIFEST_FILE_NAME))
    assert report.risk_level is RiskLevel.CRITICAL
    assert manifest["execution"]["profile"] == "malware-analysis-vm"


def test_custom_name_and_description_are_trimmed(app: ServiceGraph) -> None:
    monitor(app, ROOT)

    report = app.scaffold.create(
        ScaffoldRequest(
            category="scripts", name="  Csv-Tools ", display_name="  CSV Tools ", description="  Converte CSV.  "
        )
    )

    assert report.blueprint.folder_name == "csv-tools"
    assert report.blueprint.display_name == "CSV Tools"
    assert report.blueprint.description == "Converte CSV."
    assert report.description_pending is False


def test_missing_description_uses_placeholder_and_flags_it(app: ServiceGraph) -> None:
    monitor(app, ROOT)

    report = app.scaffold.create(ScaffoldRequest(category="scripts", name="csv_tools"))

    assert report.blueprint.description == DEFAULT_DESCRIPTION
    assert report.description_pending is True


def test_requires_root_when_nothing_is_monitored(app: ServiceGraph) -> None:
    with pytest.raises(DomainValidationError, match="Nenhum diretório monitorado"):
        app.scaffold.create(ScaffoldRequest(category="forensics", name="hash_identifier"))


def test_requires_root_when_several_directories_are_monitored(app: ServiceGraph) -> None:
    monitor(app, ROOT, OTHER_ROOT)

    with pytest.raises(DomainValidationError, match="Há 2 diretórios monitorados"):
        app.scaffold.create(ScaffoldRequest(category="forensics", name="hash_identifier"))


def test_rejects_root_nested_inside_a_monitored_directory(app: ServiceGraph) -> None:
    monitor(app, ROOT)

    with pytest.raises(DomainValidationError, match="fica dentro do diretório monitorado"):
        app.scaffold.create(ScaffoldRequest(category="forensics", name="hash_identifier", root=ROOT / "Forensics"))

    assert app.infra.scaffold_writer.written == {}


def test_rejects_identifier_already_in_the_catalog(app: ServiceGraph, tools_root: Path) -> None:
    monitor(app, ROOT)
    app.add_tool(make_tool(tools_root, manifest_id=ToolIdentifier("forensics.hash_identifier")))

    with pytest.raises(DuplicateEntityError, match=r"forensics\.hash_identifier"):
        app.scaffold.create(ScaffoldRequest(category="forensics", name="hash-identifier"))

    assert app.infra.scaffold_writer.written == {}


def test_rejects_folder_name_used_in_another_category(app: ServiceGraph) -> None:
    monitor(app, ROOT)
    app.infra.scaffold_writer.taken.add(ROOT / "Recon" / "hash_identifier")

    with pytest.raises(DuplicateEntityError, match="mesmo nome"):
        app.scaffold.create(ScaffoldRequest(category="forensics", name="hash_identifier"))

    assert app.infra.scaffold_writer.written == {}


@pytest.mark.parametrize(
    ("request_values", "message"),
    [
        ({"category": "red-team", "name": "x"}, "Categoria desconhecida"),
        ({"category": "recon", "name": "../escape"}, "Nome de ferramenta inválido"),
        ({"category": "recon", "name": "probe", "display_name": 'Nome "x"'}, "Nome exibido"),
        ({"category": "recon", "name": "probe", "description": "a\nb"}, "Descrição"),
    ],
)
def test_invalid_requests_write_nothing(app: ServiceGraph, request_values: dict[str, str], message: str) -> None:
    monitor(app, ROOT)

    with pytest.raises(DomainValidationError, match=message):
        app.scaffold.create(ScaffoldRequest(**request_values))

    assert app.infra.scaffold_writer.written == {}


def test_rejects_invalid_root(app: ServiceGraph) -> None:
    with pytest.raises(DomainValidationError, match="Diretório inválido"):
        app.scaffold.create(ScaffoldRequest(category="recon", name="probe", root=Path("relativo")))


def test_requires_an_open_session(services: ServiceGraph) -> None:
    with pytest.raises(NotAuthenticatedError):
        services.scaffold.create(ScaffoldRequest(category="recon", name="probe", root=ROOT))

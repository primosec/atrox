from __future__ import annotations

from pathlib import Path

import pytest

from atrox.application.services.report_service import MAX_REPORT_BYTES, slugify
from atrox.domain.entities import ExecutionRecord, Tool
from atrox.domain.errors import DomainValidationError, EntityNotFoundError
from atrox.domain.value_objects import AuditEventType, ExecutionStatus
from tests.fakes import DEFAULT_NOW, ServiceGraph, content_hash, make_tool


@pytest.fixture
def tool(app: ServiceGraph, tools_root: Path) -> Tool:
    return app.add_tool(make_tool(tools_root, name="Scanner Web"))


@pytest.fixture
def execution_id(app: ServiceGraph, tool: Tool) -> int:
    with app.session.unit_of_work() as uow:
        record = uow.executions.add(
            ExecutionRecord(
                tool_id=tool.id or 0, profile_id=1, status=ExecutionStatus.SUCCEEDED, started_at=DEFAULT_NOW
            )
        )
        uow.commit()
    return record.id or 0


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Relatório Final", "relatorio-final"),
        ("  Pentest: App/API v2!  ", "pentest-app-api-v2"),
        ("!!!", "relatorio"),
        ("", "relatorio"),
        ("a" * 100, "a" * 60),
        ("../../etc/passwd", "etc-passwd"),
    ],
)
def test_slugify_produces_safe_file_slug(title: str, expected: str) -> None:
    assert slugify(title) == expected


def test_create_renders_markdown_with_metadata(app: ServiceGraph, tool: Tool, execution_id: int) -> None:
    report = app.reports.create(
        "  Relatório Final ",
        "Corpo do relatório\n\n",
        tool_id=tool.id,
        execution_id=execution_id,
        scope=" app.exemplo.local ",
        environment=" lab ",
    )

    markdown = app.infra.report_store.documents[report.path]
    assert markdown.startswith("# Relatório Final\n")
    assert f"- **Data:** {DEFAULT_NOW.isoformat(timespec='seconds')}" in markdown
    assert "- **Ferramenta:** Scanner Web" in markdown
    assert f"- **Execução:** {execution_id}" in markdown
    assert "- **Escopo:** app.exemplo.local" in markdown
    assert "- **Ambiente:** lab" in markdown
    assert markdown.endswith("Corpo do relatório\n")


def test_create_omits_empty_metadata(app: ServiceGraph) -> None:
    report = app.reports.create("Notas", "texto")

    markdown = app.infra.report_store.documents[report.path]
    assert "Ferramenta" not in markdown
    assert "Execução" not in markdown


def test_create_uses_timestamped_slug(app: ServiceGraph) -> None:
    report = app.reports.create("Relatório Final", "x")

    assert report.path.name == "20260115-120000-relatorio-final.md"


def test_create_persists_reference_with_hash_and_audits(app: ServiceGraph, tool: Tool) -> None:
    expected_path = app.infra.paths.reports_dir / "20260115-120000-notas.md"
    app.infra.file_hasher.set(expected_path, content_hash("report"))

    report = app.reports.create("Notas", "x", tool_id=tool.id, scope="escopo")

    assert report.id is not None
    assert report.content_hash == content_hash("report")
    assert (report.tool_id, report.scope) == (tool.id, "escopo")
    assert app.reports.recent() == (report,)
    event = app.audit.recent(1)[0]
    assert event.event_type is AuditEventType.REPORT_CREATED
    assert event.details["report_id"] == str(report.id)


def test_create_with_unknown_tool_raises_without_writing(app: ServiceGraph) -> None:
    with pytest.raises(EntityNotFoundError):
        app.reports.create("Notas", "x", tool_id=999)

    assert app.infra.report_store.documents == {}


def test_create_with_unknown_execution_raises_without_writing(app: ServiceGraph) -> None:
    with pytest.raises(EntityNotFoundError):
        app.reports.create("Notas", "x", execution_id=999)

    assert app.infra.report_store.documents == {}


def test_create_rejects_oversized_body(app: ServiceGraph) -> None:
    with pytest.raises(DomainValidationError):
        app.reports.create("Notas", "x" * (MAX_REPORT_BYTES + 1))

    assert app.infra.report_store.documents == {}


@pytest.mark.parametrize("title", ["   ", "t" * 201])
def test_create_with_invalid_title_writes_nothing(app: ServiceGraph, title: str) -> None:
    with pytest.raises(DomainValidationError):
        app.reports.create(title, "x")

    assert app.infra.report_store.documents == {}


def test_read_returns_stored_markdown(app: ServiceGraph) -> None:
    report = app.reports.create("Notas", "conteúdo")

    assert "conteúdo" in app.reports.read(report.id or 0)


def test_export_copies_report_and_audits_destination(app: ServiceGraph, tmp_path: Path) -> None:
    report = app.reports.create("Notas", "x")

    exported = app.reports.export(report.id or 0, tmp_path / "entrega")

    assert exported == tmp_path / "entrega" / report.path.name
    event = app.audit.recent(1)[0]
    assert event.event_type is AuditEventType.REPORT_EXPORTED
    assert event.details == {"report_id": str(report.id), "destination": str(exported)}


@pytest.mark.parametrize("operation", ["read", "export"])
def test_operations_on_unknown_report_raise(app: ServiceGraph, tmp_path: Path, operation: str) -> None:
    arguments: tuple[object, ...] = (404,) if operation == "read" else (404, tmp_path)

    with pytest.raises(EntityNotFoundError):
        getattr(app.reports, operation)(*arguments)

from __future__ import annotations

import json
from pathlib import Path, PurePath

import pytest

from atrox.application.common import AppPaths
from atrox.domain.errors import BackupError, ConfirmationRequiredError
from atrox.domain.value_objects import AuditEventType, Language, RiskLevel
from tests.fakes import (
    DEFAULT_NOW,
    STRONG_PASSWORD,
    FixedClock,
    ServiceGraph,
    build_fake_infrastructure,
    build_service_graph,
    content_hash,
    make_tool,
)

EXPECTED_BACKUP_NAME = "atrox-20260115-120000-000000.db"


def test_create_writes_verified_backup_and_records_timestamp(app: ServiceGraph) -> None:
    result = app.backups.create()

    assert result.path == app.infra.paths.backups_dir / EXPECTED_BACKUP_NAME
    assert result.path.exists()
    assert result.encrypted
    assert result.created_at == DEFAULT_NOW
    assert app.backups.last_backup_at() == DEFAULT_NOW


def test_create_audits_path_and_encryption(app: ServiceGraph) -> None:
    result = app.backups.create()

    event = app.audit.recent(1)[0]
    assert event.event_type is AuditEventType.BACKUP_CREATED
    assert event.details == {"path": str(result.path), "encrypted": "true"}


def test_create_reports_plain_backup_without_encryption(app_paths: AppPaths, clock: FixedClock) -> None:
    graph = build_service_graph(build_fake_infrastructure(app_paths, clock=clock, encryption_available=False))
    graph.auth.initialize(STRONG_PASSWORD, STRONG_PASSWORD)

    result = graph.backups.create()

    assert not result.encrypted
    assert graph.audit.recent(1)[0].details["encrypted"] == "false"


def test_create_twice_in_same_second_is_rejected(app: ServiceGraph) -> None:
    app.backups.create()

    with pytest.raises(BackupError, match="Já existe"):
        app.backups.create()


def test_create_failing_verification_raises_and_keeps_previous_timestamp(app: ServiceGraph) -> None:
    app.infra.database.corrupted_backups.add(app.infra.paths.backups_dir / EXPECTED_BACKUP_NAME)

    with pytest.raises(BackupError, match="verificação"):
        app.backups.create()

    assert app.backups.last_backup_at() is None


def test_last_backup_at_is_none_without_backups(app: ServiceGraph) -> None:
    assert app.backups.last_backup_at() is None


def test_verify_delegates_to_database(app: ServiceGraph, tmp_path: Path) -> None:
    result = app.backups.create()

    assert app.backups.verify(result.path)
    assert not app.backups.verify(tmp_path / "random.db")


def test_restore_requires_confirmation(app: ServiceGraph) -> None:
    result = app.backups.create()

    with pytest.raises(ConfirmationRequiredError):
        app.backups.restore(result.path, confirmed=False)

    assert app.infra.database.restored_from == []


def test_restore_rejects_invalid_backup(app: ServiceGraph, tmp_path: Path) -> None:
    with pytest.raises(BackupError, match="inválido"):
        app.backups.restore(tmp_path / "forged.db", confirmed=True)

    assert app.infra.database.restored_from == []


def test_restore_rejects_backup_created_with_another_key(app: ServiceGraph) -> None:
    result = app.backups.create()
    app.infra.database.rekey(bytearray(b"\x07" * 32))

    with pytest.raises(BackupError):
        app.backups.restore(result.path, confirmed=True)


def test_restore_replaces_current_data_and_audits(app: ServiceGraph, tools_root: Path) -> None:
    result = app.backups.create()
    app.add_tool(make_tool(tools_root))

    app.backups.restore(result.path, confirmed=True)

    assert app.catalog.search() == ()
    assert app.infra.database.restored_from == [result.path]
    event = app.audit.recent(1)[0]
    assert event.event_type is AuditEventType.BACKUP_RESTORED
    assert event.details == {"source": str(result.path)}


def test_export_catalog_writes_json_without_private_fields(app: ServiceGraph, tools_root: Path) -> None:
    app.add_tool(
        make_tool(
            tools_root,
            name="Coletor",
            description="descrição interna",
            notes="credencial do cliente: hunter2",
            category_id=app.category("recon").id,
            language=Language.PYTHON,
            entrypoint=PurePath("main.py"),
            version="1.0",
            content_hash=content_hash("coletor"),
            risk_level=RiskLevel.MEDIUM,
            tags=frozenset({"web", "dns"}),
            favorite=True,
        )
    )

    path = app.backups.export_catalog()

    content = app.infra.export_store.files[path.name]
    document = json.loads(content)
    assert path.name == "catalog-20260115-120000.json"
    assert document["format"] == "atrox-catalog"
    assert document["version"] == 1
    assert document["exported_at"] == DEFAULT_NOW.isoformat()
    assert document["tools"] == [
        {
            "name": "Coletor",
            "category": "recon",
            "language": "python",
            "version": "1.0",
            "root_path": str(tools_root),
            "entrypoint": "main.py",
            "content_hash": str(content_hash("coletor")),
            "risk_level": "medium",
            "tags": ["dns", "web"],
            "favorite": True,
        }
    ]
    assert "hunter2" not in content
    assert "descrição interna" not in content


def test_export_catalog_handles_tool_without_optional_fields(app: ServiceGraph, tools_root: Path) -> None:
    app.add_tool(make_tool(tools_root, entrypoint=None, content_hash=None, category_id=None))

    path = app.backups.export_catalog()

    tool = json.loads(app.infra.export_store.files[path.name])["tools"][0]
    assert (tool["category"], tool["entrypoint"], tool["content_hash"]) == ("", "", "")


def test_export_catalog_audits_export(app: ServiceGraph) -> None:
    path = app.backups.export_catalog()

    event = app.audit.recent(1)[0]
    assert event.event_type is AuditEventType.CATALOG_EXPORTED
    assert event.details == {"path": str(path)}

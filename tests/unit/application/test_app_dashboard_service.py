from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from atrox.application.common import AppPaths
from atrox.domain.entities import ExecutionRecord
from atrox.domain.errors import HypervisorUnavailableError
from atrox.domain.value_objects import ExecutionStatus, LabPurpose
from tests.fakes import (
    DEFAULT_NOW,
    OPERATIONAL_STATUS,
    STRONG_PASSWORD,
    FixedClock,
    ServiceGraph,
    build_fake_infrastructure,
    build_service_graph,
    make_tool,
)

NO_DIRECTORIES = "Nenhum diretório de ferramentas configurado"
NO_ENCRYPTION = "Banco de dados sem criptografia: SQLCipher indisponível neste ambiente"


@pytest.fixture
def watched_app(app: ServiceGraph, tools_root: Path) -> ServiceGraph:
    app.scanner.add_directory(tools_root)
    return app


def _add_execution(app: ServiceGraph, status: ExecutionStatus) -> None:
    with app.session.unit_of_work() as uow:
        uow.executions.add(ExecutionRecord(tool_id=1, profile_id=1, status=status, started_at=DEFAULT_NOW))
        uow.commit()


def test_snapshot_counts_tools_by_category_sorted_by_count(app: ServiceGraph, tmp_path: Path) -> None:
    recon = app.category("recon").id
    app.add_tool(make_tool(tmp_path / "a", category_id=recon))
    app.add_tool(make_tool(tmp_path / "b", category_id=recon))
    app.add_tool(make_tool(tmp_path / "c", category_id=None, favorite=True))

    snapshot = app.dashboard.snapshot()

    assert snapshot.total_tools == 3
    assert [(item.category, item.count) for item in snapshot.tools_by_category] == [("Recon", 2), ("Sem categoria", 1)]
    assert [tool.source_path for tool in snapshot.favorites] == [tmp_path / "c"]


def test_snapshot_counts_running_executions_and_labs(app: ServiceGraph) -> None:
    _add_execution(app, ExecutionStatus.RUNNING)
    _add_execution(app, ExecutionStatus.SUCCEEDED)
    app.labs.register("Lab", LabPurpose.GENERAL, "kali")

    snapshot = app.dashboard.snapshot()

    assert snapshot.running_executions == 1
    assert len(snapshot.recent_executions) == 2
    assert snapshot.labs_count == 1


def test_snapshot_includes_database_status(app: ServiceGraph) -> None:
    app.backups.create()

    snapshot = app.dashboard.snapshot()

    assert snapshot.database.integrity_ok
    assert snapshot.database.last_backup_at == DEFAULT_NOW
    assert snapshot.database.info.path == app.infra.paths.database_file
    assert snapshot.generated_at == DEFAULT_NOW
    assert snapshot.recent_audit
    assert snapshot.recent_reports == ()


def test_snapshot_reports_integrity_failure(app: ServiceGraph) -> None:
    storage = app.infra.gateway.storage
    assert storage is not None
    storage.integrity_ok = False

    assert not app.dashboard.snapshot().database.integrity_ok


def test_snapshot_without_warnings_when_environment_is_healthy(watched_app: ServiceGraph) -> None:
    assert watched_app.dashboard.snapshot().warnings == ()


def test_snapshot_warns_when_no_directories_configured(app: ServiceGraph) -> None:
    assert NO_DIRECTORIES in app.dashboard.snapshot().warnings


def test_snapshot_warns_when_database_is_not_encrypted(
    app_paths: AppPaths, clock: FixedClock, tools_root: Path
) -> None:
    graph = build_service_graph(build_fake_infrastructure(app_paths, clock=clock, encryption_available=False))
    graph.auth.initialize(STRONG_PASSWORD, STRONG_PASSWORD)
    graph.scanner.add_directory(tools_root)

    assert graph.dashboard.snapshot().warnings == (NO_ENCRYPTION,)


def test_snapshot_warns_when_platform_has_no_virtualization(watched_app: ServiceGraph) -> None:
    watched_app.infra.hypervisor.virtualization_status = replace(OPERATIONAL_STATUS, supported_platform=False)

    assert watched_app.dashboard.snapshot().warnings == ("Integração QEMU/KVM indisponível nesta plataforma",)


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"kvm_available": False}, ("KVM indisponível: /dev/kvm não acessível",)),
        ({"qemu_installed": False}, ("QEMU não encontrado",)),
        ({"libvirt_client_installed": False}, ("Cliente libvirt (virsh) não encontrado",)),
        ({"libvirt_reachable": False}, ("libvirt instalado, mas a conexão não está acessível",)),
        (
            {"libvirt_client_installed": False, "libvirt_reachable": False},
            ("Cliente libvirt (virsh) não encontrado",),
        ),
    ],
)
def test_snapshot_warns_about_missing_virtualization_components(
    watched_app: ServiceGraph, changes: dict[str, Any], expected: tuple[str, ...]
) -> None:
    watched_app.infra.hypervisor.virtualization_status = replace(OPERATIONAL_STATUS, **changes)

    assert watched_app.dashboard.snapshot().warnings == expected


def test_snapshot_survives_hypervisor_errors(watched_app: ServiceGraph) -> None:
    watched_app.infra.hypervisor.status_error = HypervisorUnavailableError("virsh travou")

    warnings = watched_app.dashboard.snapshot().warnings

    assert warnings == ("Não foi possível verificar a virtualização: virsh travou",)


def test_snapshot_queries_configured_connection_uri(watched_app: ServiceGraph) -> None:
    store = watched_app.infra.settings_store
    store.save(
        replace(store.load(), virtualization=replace(store.load().virtualization, connection_uri="qemu:///session"))
    )

    watched_app.dashboard.snapshot()

    assert watched_app.infra.hypervisor.queried_uris == ["qemu:///session"]

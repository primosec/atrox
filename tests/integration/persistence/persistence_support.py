from __future__ import annotations

import secrets
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePath
from typing import Any

from atrox.domain.entities import (
    AuditEvent,
    Category,
    ExecutionProfile,
    ExecutionRecord,
    LabEnvironment,
    ReportReference,
    Tool,
    WatchedDirectory,
)
from atrox.domain.value_objects import (
    AuditEventType,
    ContentHash,
    ExecutionStatus,
    IsolationLevel,
    LabPurpose,
    Language,
    RiskLevel,
)

REFERENCE_TIME = datetime(2026, 3, 14, 12, 0, 0, tzinfo=UTC)
SAMPLE_DIGEST = "a" * 64


def new_key() -> bytearray:
    return bytearray(secrets.token_bytes(32))


def at(minutes: int) -> datetime:
    return REFERENCE_TIME + timedelta(minutes=minutes)


def make_tool(name: str = "port-scanner", **overrides: Any) -> Tool:
    tool = Tool(
        name=name,
        root_path=Path("/opt/tools") / name,
        language=Language.PYTHON,
        description="Ferramenta de teste",
        entrypoint=PurePath("main.py"),
        version="1.0.0",
        content_hash=ContentHash.sha256(SAMPLE_DIGEST),
        risk_level=RiskLevel.LOW,
        notes="",
        tags=frozenset({"recon"}),
        created_at=REFERENCE_TIME,
        updated_at=REFERENCE_TIME,
        last_scanned_at=REFERENCE_TIME,
        source_path=Path("/opt/tools") / name,
    )
    return replace(tool, **overrides)


def make_category(slug: str = "recon", name: str = "Recon") -> Category:
    return Category(slug=slug, name=name, description=f"Categoria {name}")


def make_profile(slug: str = "host-test", isolation: IsolationLevel = IsolationLevel.HOST) -> ExecutionProfile:
    return ExecutionProfile(
        slug=slug,
        name=f"Perfil {slug}",
        isolation=isolation,
        description="Perfil de teste",
        allowed_interpreters=frozenset({"python3", "bash"}),
        network_allowed=True,
        timeout_seconds=120,
        max_output_bytes=4_096,
    )


def make_execution(
    tool_id: int,
    profile_id: int,
    started_minute: int = 0,
    status: ExecutionStatus = ExecutionStatus.SUCCEEDED,
    environment_id: int | None = None,
) -> ExecutionRecord:
    return ExecutionRecord(
        tool_id=tool_id,
        profile_id=profile_id,
        status=status,
        started_at=at(started_minute),
        command_summary="python3 main.py --help",
        finished_at=None if status is ExecutionStatus.RUNNING else at(started_minute + 1),
        exit_code=None if status is ExecutionStatus.RUNNING else 0,
        log_path=Path("/var/log/atrox/execution.log"),
        environment_id=environment_id,
    )


def make_lab(name: str = "lab-alpha", purpose: LabPurpose = LabPurpose.PENTEST) -> LabEnvironment:
    return LabEnvironment(
        name=name,
        purpose=purpose,
        domain_name=f"{name}-vm",
        clean_snapshot="clean",
        notes="Laboratório de teste",
        created_at=REFERENCE_TIME,
    )


def make_audit_event(minute: int = 0, event_type: AuditEventType = AuditEventType.LOGIN_SUCCEEDED) -> AuditEvent:
    return AuditEvent(
        event_type=event_type,
        occurred_at=at(minute),
        message="Evento de teste",
        details={"origem": "teste", "tentativa": str(minute)},
    )


def make_report(minute: int = 0, tool_id: int | None = None, execution_id: int | None = None) -> ReportReference:
    return ReportReference(
        title=f"Relatório {minute}",
        path=Path(f"/data/reports/report-{minute}.md"),
        created_at=at(minute),
        content_hash=ContentHash.sha256(SAMPLE_DIGEST),
        tool_id=tool_id,
        execution_id=execution_id,
        scope="Escopo autorizado",
        environment="lab-alpha",
    )


def make_directory(path: str = "/srv/tools") -> WatchedDirectory:
    return WatchedDirectory(path=Path(path), added_at=REFERENCE_TIME)

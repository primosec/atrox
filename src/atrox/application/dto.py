from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePath, PurePosixPath

from atrox.domain.entities import (
    AuditEvent,
    Category,
    ExecutionProfile,
    ExecutionRecord,
    ReportReference,
    ScanFailed,
    ScanWarning,
    Tool,
    ToolBlueprint,
)
from atrox.domain.ports import CommandSpec, DatabaseInfo
from atrox.domain.value_objects import ContentHash, IntegrityStatus, Language, RiskLevel, ToolState


@dataclass(frozen=True, slots=True)
class ToolUpdate:
    name: str
    description: str = ""
    category_id: int | None = None
    language: Language = Language.UNKNOWN
    entrypoint: PurePath | None = None
    version: str = ""
    risk_level: RiskLevel = RiskLevel.UNKNOWN
    notes: str = ""
    tags: tuple[str, ...] = ()
    enabled: bool = True


@dataclass(frozen=True, slots=True)
class ManualToolRegistration:
    name: str
    root_path: Path
    entrypoint: PurePath | None = None
    language: Language = Language.UNKNOWN
    category_id: int | None = None
    description: str = ""
    tags: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ToolDetails:
    tool: Tool
    category: Category | None
    profile: ExecutionProfile | None
    recent_executions: tuple[ExecutionRecord, ...]
    suggested_profile: ExecutionProfile | None = None


@dataclass(frozen=True, slots=True)
class ToolOverview:
    details: ToolDetails
    state: ToolState
    integrity: IntegrityStatus
    current_hash: ContentHash | None
    last_execution: ExecutionRecord | None
    last_output: tuple[str, ...] = ()

    @property
    def tool(self) -> Tool:
        return self.details.tool

    @property
    def awaits_approval(self) -> bool:
        suggested = self.details.suggested_profile
        return suggested is not None and suggested.id != self.tool.execution_profile_id


@dataclass(frozen=True, slots=True)
class ScanReport:
    directories: int
    discovered: int
    created: int
    updated: int
    content_changed: int
    skipped: int
    failures: tuple[ScanFailed, ...]
    cancelled: bool
    started_at: datetime
    finished_at: datetime
    warnings: tuple[ScanWarning, ...] = ()


@dataclass(frozen=True, slots=True)
class ExecutionRequest:
    tool_id: int
    profile_id: int | None = None
    arguments: tuple[str, ...] = ()
    parameter_values: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class ExecutionPlan:
    request: ExecutionRequest
    tool: Tool
    profile: ExecutionProfile | None
    command: CommandSpec | None
    blockers: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    network_policy: str = ""
    mounted_paths: tuple[Path, ...] = ()
    display_arguments: tuple[str, ...] = ()
    structured_output: bool = False

    @property
    def can_execute(self) -> bool:
        return not self.blockers and self.command is not None and self.profile is not None


@dataclass(frozen=True, slots=True)
class CategoryCount:
    category: str
    count: int


@dataclass(frozen=True, slots=True)
class DatabaseStatus:
    info: DatabaseInfo
    integrity_ok: bool
    last_backup_at: datetime | None


@dataclass(frozen=True, slots=True)
class DashboardSnapshot:
    total_tools: int
    tools_by_category: tuple[CategoryCount, ...]
    favorites: tuple[Tool, ...]
    recent_executions: tuple[ExecutionRecord, ...]
    running_executions: int
    labs_count: int
    recent_audit: tuple[AuditEvent, ...]
    recent_reports: tuple[ReportReference, ...]
    warnings: tuple[str, ...]
    database: DatabaseStatus
    generated_at: datetime = field(default_factory=datetime.now)


@dataclass(frozen=True, slots=True)
class BackupResult:
    path: Path
    encrypted: bool
    created_at: datetime


@dataclass(frozen=True, slots=True)
class ScaffoldRequest:
    category: str
    name: str
    root: Path | None = None
    display_name: str = ""
    description: str = ""


@dataclass(frozen=True, slots=True)
class ScaffoldReport:
    blueprint: ToolBlueprint
    location: Path
    root: Path
    risk_level: RiskLevel
    files: tuple[PurePosixPath, ...]
    root_monitored: bool
    description_pending: bool

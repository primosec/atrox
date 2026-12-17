from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import TracebackType
from typing import Protocol, Self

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
from atrox.domain.value_objects import Language, RiskLevel, ToolIdentifier


@dataclass(frozen=True, slots=True)
class ToolQuery:
    text: str = ""
    category_id: int | None = None
    language: Language | None = None
    risk_level: RiskLevel | None = None
    tag: str | None = None
    favorites_only: bool = False
    enabled_only: bool = False
    limit: int = 500
    offset: int = 0


class ToolRepository(Protocol):
    def get(self, tool_id: int) -> Tool | None: ...

    def find_by_source(self, source_path: Path) -> Tool | None: ...

    def find_by_manifest_id(self, manifest_id: ToolIdentifier) -> Tool | None: ...

    def search(self, query: ToolQuery) -> Sequence[Tool]: ...

    def list_all(self) -> Sequence[Tool]: ...

    def count(self) -> int: ...

    def count_by_category(self) -> Sequence[tuple[int | None, int]]: ...

    def add(self, tool: Tool) -> Tool: ...

    def update(self, tool: Tool) -> Tool: ...

    def delete(self, tool_id: int) -> None: ...

    def list_tags(self) -> Sequence[str]: ...


class CategoryRepository(Protocol):
    def get(self, category_id: int) -> Category | None: ...

    def get_by_slug(self, slug: str) -> Category | None: ...

    def list(self) -> Sequence[Category]: ...

    def add(self, category: Category) -> Category: ...


class ExecutionProfileRepository(Protocol):
    def get(self, profile_id: int) -> ExecutionProfile | None: ...

    def get_by_slug(self, slug: str) -> ExecutionProfile | None: ...

    def list(self) -> Sequence[ExecutionProfile]: ...

    def add(self, profile: ExecutionProfile) -> ExecutionProfile: ...

    def update(self, profile: ExecutionProfile) -> ExecutionProfile: ...


class ExecutionHistoryRepository(Protocol):
    def get(self, execution_id: int) -> ExecutionRecord | None: ...

    def add(self, record: ExecutionRecord) -> ExecutionRecord: ...

    def update(self, record: ExecutionRecord) -> ExecutionRecord: ...

    def recent(self, limit: int) -> Sequence[ExecutionRecord]: ...

    def count_running(self) -> int: ...

    def for_tool(self, tool_id: int, limit: int) -> Sequence[ExecutionRecord]: ...

    def mark_interrupted(self, finished_at: datetime) -> int: ...


class LabRepository(Protocol):
    def get(self, lab_id: int) -> LabEnvironment | None: ...

    def get_by_name(self, name: str) -> LabEnvironment | None: ...

    def list(self) -> Sequence[LabEnvironment]: ...

    def add(self, lab: LabEnvironment) -> LabEnvironment: ...

    def delete(self, lab_id: int) -> None: ...

    def count(self) -> int: ...


class AuditRepository(Protocol):
    def add(self, event: AuditEvent) -> AuditEvent: ...

    def recent(self, limit: int) -> Sequence[AuditEvent]: ...


class ReportRepository(Protocol):
    def get(self, report_id: int) -> ReportReference | None: ...

    def add(self, report: ReportReference) -> ReportReference: ...

    def recent(self, limit: int) -> Sequence[ReportReference]: ...


class WatchedDirectoryRepository(Protocol):
    def get(self, directory_id: int) -> WatchedDirectory | None: ...

    def get_by_path(self, path: Path) -> WatchedDirectory | None: ...

    def list(self) -> Sequence[WatchedDirectory]: ...

    def add(self, directory: WatchedDirectory) -> WatchedDirectory: ...

    def delete(self, directory_id: int) -> None: ...


class KeyValueRepository(Protocol):
    def get(self, key: str) -> str | None: ...

    def set(self, key: str, value: str) -> None: ...


class UnitOfWork(Protocol):
    tools: ToolRepository
    categories: CategoryRepository
    profiles: ExecutionProfileRepository
    executions: ExecutionHistoryRepository
    labs: LabRepository
    audit: AuditRepository
    reports: ReportRepository
    directories: WatchedDirectoryRepository
    settings: KeyValueRepository

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...


UnitOfWorkFactory = Callable[[], UnitOfWork]

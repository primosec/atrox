from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from types import TracebackType
from typing import Self

from atrox.domain.ports import (
    AuditRepository,
    CategoryRepository,
    ExecutionHistoryRepository,
    ExecutionProfileRepository,
    KeyValueRepository,
    LabRepository,
    ReportRepository,
    ToolRepository,
    WatchedDirectoryRepository,
)
from tests.fakes.repositories import (
    InMemoryAuditRepository,
    InMemoryCategoryRepository,
    InMemoryExecutionHistoryRepository,
    InMemoryExecutionProfileRepository,
    InMemoryKeyValueRepository,
    InMemoryLabRepository,
    InMemoryReportRepository,
    InMemoryToolRepository,
    InMemoryWatchedDirectoryRepository,
)
from tests.fakes.tables import InMemoryTables


@dataclass(frozen=True, slots=True)
class BackupImage:
    tables: InMemoryTables
    key: bytes | None


@dataclass(slots=True)
class InMemoryStorage:
    tables: InMemoryTables = field(default_factory=InMemoryTables)
    key: bytes | None = None
    integrity_ok: bool = True
    commit_count: int = 0
    rollback_count: int = 0
    backups: dict[Path, BackupImage] = field(default_factory=dict)


class InMemoryUnitOfWork:
    def __init__(self, storage: InMemoryStorage) -> None:
        self._storage = storage
        self._working = storage.tables.copy()
        self.tools: ToolRepository = InMemoryToolRepository(self._working)
        self.categories: CategoryRepository = InMemoryCategoryRepository(self._working)
        self.profiles: ExecutionProfileRepository = InMemoryExecutionProfileRepository(self._working)
        self.executions: ExecutionHistoryRepository = InMemoryExecutionHistoryRepository(self._working)
        self.labs: LabRepository = InMemoryLabRepository(self._working)
        self.audit: AuditRepository = InMemoryAuditRepository(self._working)
        self.reports: ReportRepository = InMemoryReportRepository(self._working)
        self.directories: WatchedDirectoryRepository = InMemoryWatchedDirectoryRepository(self._working)
        self.settings: KeyValueRepository = InMemoryKeyValueRepository(self._working)

    def __enter__(self) -> Self:
        self._working.load(self._storage.tables)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._working.load(self._storage.tables)

    def commit(self) -> None:
        self._storage.tables = self._working.copy()
        self._storage.commit_count += 1

    def rollback(self) -> None:
        self._working.load(self._storage.tables)
        self._storage.rollback_count += 1

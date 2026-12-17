from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import replace
from datetime import datetime
from pathlib import Path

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
from atrox.domain.errors import DuplicateEntityError, EntityNotFoundError
from atrox.domain.ports import ToolQuery
from atrox.domain.value_objects import ExecutionStatus, ToolIdentifier
from tests.fakes.tables import InMemoryTables


def _matches_text(tool: Tool, text: str) -> bool:
    needle = text.strip().lower()
    if not needle:
        return True
    manifest_id = tool.manifest_id.value if tool.manifest_id else ""
    haystack = (tool.name.lower(), tool.description.lower(), manifest_id, *tool.tags)
    return any(needle in value for value in haystack)


def _matches_query(tool: Tool, query: ToolQuery) -> bool:
    checks = (
        _matches_text(tool, query.text),
        query.category_id is None or tool.category_id == query.category_id,
        query.language is None or tool.language is query.language,
        query.risk_level is None or tool.risk_level is query.risk_level,
        query.tag is None or query.tag in tool.tags,
        not query.favorites_only or tool.favorite,
        not query.enabled_only or tool.enabled,
    )
    return all(checks)


class InMemoryToolRepository:
    def __init__(self, tables: InMemoryTables) -> None:
        self._tables = tables

    def get(self, tool_id: int) -> Tool | None:
        return self._tables.tools.get(tool_id)

    def find_by_source(self, source_path: Path) -> Tool | None:
        return next((tool for tool in self._tables.tools.values() if tool.source_path == source_path), None)

    def find_by_manifest_id(self, manifest_id: ToolIdentifier) -> Tool | None:
        return next((tool for tool in self._tables.tools.values() if tool.manifest_id == manifest_id), None)

    def search(self, query: ToolQuery) -> Sequence[Tool]:
        matching = sorted(
            (tool for tool in self._tables.tools.values() if _matches_query(tool, query)),
            key=lambda tool: (tool.name.lower(), tool.id or 0),
        )
        return tuple(matching[query.offset : query.offset + query.limit])

    def list_all(self) -> Sequence[Tool]:
        return tuple(self._tables.tools[key] for key in sorted(self._tables.tools))

    def count(self) -> int:
        return len(self._tables.tools)

    def count_by_category(self) -> Sequence[tuple[int | None, int]]:
        counter = Counter(tool.category_id for tool in self._tables.tools.values())
        return tuple(sorted(counter.items(), key=lambda item: (item[0] is None, item[0] or 0)))

    def add(self, tool: Tool) -> Tool:
        if tool.source_path is not None and self.find_by_source(tool.source_path) is not None:
            raise DuplicateEntityError("Ferramenta", tool.source_path)
        self._ensure_unique_manifest_id(tool)
        stored = replace(tool, id=self._tables.next_id("tools"))
        self._tables.tools[stored.id or 0] = stored
        return stored

    def update(self, tool: Tool) -> Tool:
        if tool.id is None or tool.id not in self._tables.tools:
            raise EntityNotFoundError("Ferramenta", tool.id)
        self._ensure_unique_manifest_id(tool)
        self._tables.tools[tool.id] = tool
        return tool

    def _ensure_unique_manifest_id(self, tool: Tool) -> None:
        if tool.manifest_id is None:
            return
        owner = self.find_by_manifest_id(tool.manifest_id)
        if owner is not None and owner.id != tool.id:
            raise DuplicateEntityError("Ferramenta", tool.manifest_id)

    def delete(self, tool_id: int) -> None:
        if self._tables.tools.pop(tool_id, None) is None:
            raise EntityNotFoundError("Ferramenta", tool_id)

    def list_tags(self) -> Sequence[str]:
        return tuple(sorted({tag for tool in self._tables.tools.values() for tag in tool.tags}))


class InMemoryCategoryRepository:
    def __init__(self, tables: InMemoryTables) -> None:
        self._tables = tables

    def get(self, category_id: int) -> Category | None:
        return self._tables.categories.get(category_id)

    def get_by_slug(self, slug: str) -> Category | None:
        return next((item for item in self._tables.categories.values() if item.slug == slug), None)

    def list(self) -> Sequence[Category]:
        return tuple(sorted(self._tables.categories.values(), key=lambda item: item.name.lower()))

    def add(self, category: Category) -> Category:
        if self.get_by_slug(category.slug) is not None:
            raise DuplicateEntityError("Categoria", category.slug)
        stored = replace(category, id=self._tables.next_id("categories"))
        self._tables.categories[stored.id or 0] = stored
        return stored


class InMemoryExecutionProfileRepository:
    def __init__(self, tables: InMemoryTables) -> None:
        self._tables = tables

    def get(self, profile_id: int) -> ExecutionProfile | None:
        return self._tables.profiles.get(profile_id)

    def get_by_slug(self, slug: str) -> ExecutionProfile | None:
        return next((item for item in self._tables.profiles.values() if item.slug == slug), None)

    def list(self) -> Sequence[ExecutionProfile]:
        return tuple(self._tables.profiles[key] for key in sorted(self._tables.profiles))

    def add(self, profile: ExecutionProfile) -> ExecutionProfile:
        if self.get_by_slug(profile.slug) is not None:
            raise DuplicateEntityError("Perfil de execução", profile.slug)
        stored = replace(profile, id=self._tables.next_id("profiles"))
        self._tables.profiles[stored.id or 0] = stored
        return stored

    def update(self, profile: ExecutionProfile) -> ExecutionProfile:
        if profile.id is None or profile.id not in self._tables.profiles:
            raise EntityNotFoundError("Perfil de execução", profile.id)
        self._tables.profiles[profile.id] = profile
        return profile


class InMemoryExecutionHistoryRepository:
    def __init__(self, tables: InMemoryTables) -> None:
        self._tables = tables

    def get(self, execution_id: int) -> ExecutionRecord | None:
        return self._tables.executions.get(execution_id)

    def add(self, record: ExecutionRecord) -> ExecutionRecord:
        stored = replace(record, id=self._tables.next_id("executions"))
        self._tables.executions[stored.id or 0] = stored
        return stored

    def update(self, record: ExecutionRecord) -> ExecutionRecord:
        if record.id is None or record.id not in self._tables.executions:
            raise EntityNotFoundError("Execução", record.id)
        self._tables.executions[record.id] = record
        return record

    def recent(self, limit: int) -> Sequence[ExecutionRecord]:
        return self._newest_first(self._tables.executions.values())[:limit]

    def count_running(self) -> int:
        return sum(1 for record in self._tables.executions.values() if record.status is ExecutionStatus.RUNNING)

    def for_tool(self, tool_id: int, limit: int) -> Sequence[ExecutionRecord]:
        owned = (record for record in self._tables.executions.values() if record.tool_id == tool_id)
        return self._newest_first(owned)[:limit]

    def mark_interrupted(self, finished_at: datetime) -> int:
        running = [record for record in self._tables.executions.values() if record.status is ExecutionStatus.RUNNING]
        for record in running:
            self._tables.executions[record.id or 0] = replace(
                record, status=ExecutionStatus.FAILED, finished_at=finished_at
            )
        return len(running)

    @staticmethod
    def _newest_first(records: Iterable[ExecutionRecord]) -> tuple[ExecutionRecord, ...]:
        return tuple(sorted(records, key=lambda record: (record.started_at, record.id or 0), reverse=True))


class InMemoryLabRepository:
    def __init__(self, tables: InMemoryTables) -> None:
        self._tables = tables

    def get(self, lab_id: int) -> LabEnvironment | None:
        return self._tables.labs.get(lab_id)

    def get_by_name(self, name: str) -> LabEnvironment | None:
        return next((lab for lab in self._tables.labs.values() if lab.name == name), None)

    def list(self) -> Sequence[LabEnvironment]:
        return tuple(sorted(self._tables.labs.values(), key=lambda lab: lab.name.lower()))

    def add(self, lab: LabEnvironment) -> LabEnvironment:
        if self.get_by_name(lab.name) is not None:
            raise DuplicateEntityError("Laboratório", lab.name)
        stored = replace(lab, id=self._tables.next_id("labs"))
        self._tables.labs[stored.id or 0] = stored
        return stored

    def delete(self, lab_id: int) -> None:
        if self._tables.labs.pop(lab_id, None) is None:
            raise EntityNotFoundError("Laboratório", lab_id)

    def count(self) -> int:
        return len(self._tables.labs)


class InMemoryAuditRepository:
    def __init__(self, tables: InMemoryTables) -> None:
        self._tables = tables

    def add(self, event: AuditEvent) -> AuditEvent:
        stored = replace(event, id=self._tables.next_id("audit"))
        self._tables.audit[stored.id or 0] = stored
        return stored

    def recent(self, limit: int) -> Sequence[AuditEvent]:
        return tuple(self._tables.audit[key] for key in sorted(self._tables.audit, reverse=True))[:limit]


class InMemoryReportRepository:
    def __init__(self, tables: InMemoryTables) -> None:
        self._tables = tables

    def get(self, report_id: int) -> ReportReference | None:
        return self._tables.reports.get(report_id)

    def add(self, report: ReportReference) -> ReportReference:
        stored = replace(report, id=self._tables.next_id("reports"))
        self._tables.reports[stored.id or 0] = stored
        return stored

    def recent(self, limit: int) -> Sequence[ReportReference]:
        return tuple(self._tables.reports[key] for key in sorted(self._tables.reports, reverse=True))[:limit]


class InMemoryWatchedDirectoryRepository:
    def __init__(self, tables: InMemoryTables) -> None:
        self._tables = tables

    def get(self, directory_id: int) -> WatchedDirectory | None:
        return self._tables.directories.get(directory_id)

    def get_by_path(self, path: Path) -> WatchedDirectory | None:
        return next((item for item in self._tables.directories.values() if item.path == path), None)

    def list(self) -> Sequence[WatchedDirectory]:
        return tuple(self._tables.directories[key] for key in sorted(self._tables.directories))

    def add(self, directory: WatchedDirectory) -> WatchedDirectory:
        if self.get_by_path(directory.path) is not None:
            raise DuplicateEntityError("Diretório monitorado", directory.path)
        stored = replace(directory, id=self._tables.next_id("directories"))
        self._tables.directories[stored.id or 0] = stored
        return stored

    def delete(self, directory_id: int) -> None:
        if self._tables.directories.pop(directory_id, None) is None:
            raise EntityNotFoundError("Diretório monitorado", directory_id)


class InMemoryKeyValueRepository:
    def __init__(self, tables: InMemoryTables) -> None:
        self._tables = tables

    def get(self, key: str) -> str | None:
        return self._tables.settings.get(key)

    def set(self, key: str, value: str) -> None:
        self._tables.settings[key] = value

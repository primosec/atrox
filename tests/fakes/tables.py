from __future__ import annotations

from dataclasses import dataclass, field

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


@dataclass(slots=True)
class InMemoryTables:
    tools: dict[int, Tool] = field(default_factory=dict)
    categories: dict[int, Category] = field(default_factory=dict)
    profiles: dict[int, ExecutionProfile] = field(default_factory=dict)
    executions: dict[int, ExecutionRecord] = field(default_factory=dict)
    labs: dict[int, LabEnvironment] = field(default_factory=dict)
    audit: dict[int, AuditEvent] = field(default_factory=dict)
    reports: dict[int, ReportReference] = field(default_factory=dict)
    directories: dict[int, WatchedDirectory] = field(default_factory=dict)
    settings: dict[str, str] = field(default_factory=dict)
    sequences: dict[str, int] = field(default_factory=dict)

    def copy(self) -> InMemoryTables:
        clone = InMemoryTables()
        clone.load(self)
        return clone

    def load(self, source: InMemoryTables) -> None:
        self.tools = dict(source.tools)
        self.categories = dict(source.categories)
        self.profiles = dict(source.profiles)
        self.executions = dict(source.executions)
        self.labs = dict(source.labs)
        self.audit = dict(source.audit)
        self.reports = dict(source.reports)
        self.directories = dict(source.directories)
        self.settings = dict(source.settings)
        self.sequences = dict(source.sequences)

    def next_id(self, table: str) -> int:
        value = self.sequences.get(table, 0) + 1
        self.sequences[table] = value
        return value

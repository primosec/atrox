from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Protocol

from atrox.application.dto import ScanReport
from atrox.application.services.audit_service import AuditService
from atrox.application.session import Session
from atrox.application.settings import SettingsStore
from atrox.domain.entities import (
    Category,
    DiscoveredTool,
    PathSkipped,
    ScanEvent,
    ScanFailed,
    Tool,
    ToolDiscovered,
    WatchedDirectory,
    normalize_tag,
)
from atrox.domain.entities.tool import MAX_NAME_LENGTH
from atrox.domain.errors import DomainValidationError, DuplicateEntityError, EntityNotFoundError
from atrox.domain.ports import Clock, FileScanner, UnitOfWork
from atrox.domain.services import UNCATEGORIZED_SLUG, RiskAssessor
from atrox.domain.value_objects import AuditEventType, Language, RiskLevel

ScanListener = Callable[[ScanEvent], None]


class ScanControl(Protocol):
    @property
    def cancelled(self) -> bool: ...

    def wait_if_paused(self, timeout: float | None = None) -> bool: ...


class _ScanCounters:
    def __init__(self) -> None:
        self.discovered = 0
        self.created = 0
        self.updated = 0
        self.content_changed = 0
        self.skipped = 0
        self.failures: list[ScanFailed] = []


class ScanService:
    def __init__(
        self,
        *,
        session: Session,
        scanner: FileScanner,
        settings: SettingsStore,
        risk_assessor: RiskAssessor,
        clock: Clock,
        audit: AuditService,
    ) -> None:
        self._session = session
        self._scanner = scanner
        self._settings = settings
        self._risk = risk_assessor
        self._clock = clock
        self._audit = audit

    def directories(self) -> Sequence[WatchedDirectory]:
        with self._session.unit_of_work() as uow:
            return uow.directories.list()

    def add_directory(self, path: Path) -> WatchedDirectory:
        root = self._scanner.validate_root(path)
        with self._session.unit_of_work() as uow:
            if uow.directories.get_by_path(root) is not None:
                raise DuplicateEntityError("Diretório monitorado", root)
            stored = uow.directories.add(WatchedDirectory(path=root, added_at=self._clock.now()))
            self._audit.record(
                AuditEventType.DIRECTORY_ADDED, "Diretório monitorado adicionado", {"path": str(root)}, uow=uow
            )
            uow.commit()
            return stored

    def remove_directory(self, directory_id: int) -> None:
        with self._session.unit_of_work() as uow:
            directory = uow.directories.get(directory_id)
            if directory is None:
                raise EntityNotFoundError("Diretório monitorado", directory_id)
            uow.directories.delete(directory_id)
            self._audit.record(
                AuditEventType.DIRECTORY_REMOVED,
                "Diretório monitorado removido",
                {"path": str(directory.path)},
                uow=uow,
            )
            uow.commit()

    def scan(self, control: ScanControl, listener: ScanListener | None = None) -> ScanReport:
        started_at = self._clock.now()
        options = self._settings.load().scanner.scan_options()
        counters = _ScanCounters()
        directories = [directory for directory in self.directories() if directory.enabled]
        for directory in directories:
            if control.cancelled:
                break
            with self._session.unit_of_work() as uow:
                categories = {category.slug: category for category in uow.categories.list()}
                for event in self._scanner.scan(directory.path, options, control):
                    control.wait_if_paused()
                    if self._should_stop(control):
                        break
                    self._handle_event(uow, event, categories, counters, started_at)
                    if listener is not None:
                        listener(event)
                uow.commit()
        report = ScanReport(
            directories=len(directories),
            discovered=counters.discovered,
            created=counters.created,
            updated=counters.updated,
            content_changed=counters.content_changed,
            skipped=counters.skipped,
            failures=tuple(counters.failures),
            cancelled=control.cancelled,
            started_at=started_at,
            finished_at=self._clock.now(),
        )
        self._audit.record(
            AuditEventType.SCAN_COMPLETED,
            "Varredura concluída" if not report.cancelled else "Varredura cancelada",
            {
                "directories": str(report.directories),
                "discovered": str(report.discovered),
                "created": str(report.created),
                "updated": str(report.updated),
                "content_changed": str(report.content_changed),
                "failures": str(len(report.failures)),
            },
        )
        return report

    @staticmethod
    def _should_stop(control: ScanControl) -> bool:
        return control.cancelled

    def _handle_event(
        self,
        uow: UnitOfWork,
        event: ScanEvent,
        categories: dict[str, Category],
        counters: _ScanCounters,
        scanned_at: datetime,
    ) -> None:
        match event:
            case ToolDiscovered(tool=discovered):
                counters.discovered += 1
                try:
                    self._upsert(uow, discovered, categories, counters, scanned_at)
                except DomainValidationError as error:
                    counters.failures.append(ScanFailed(discovered.source_path, str(error)))
            case PathSkipped():
                counters.skipped += 1
            case ScanFailed():
                counters.failures.append(event)
            case _:
                pass

    def _upsert(
        self,
        uow: UnitOfWork,
        discovered: DiscoveredTool,
        categories: dict[str, Category],
        counters: _ScanCounters,
        scanned_at: datetime,
    ) -> None:
        category = self._resolve_category(discovered, categories)
        risk = self._risk.assess(discovered, category.slug if category else None)
        existing = uow.tools.find_by_source(discovered.source_path)
        if existing is None:
            created = uow.tools.add(self._new_tool(discovered, category, risk, scanned_at))
            counters.created += 1
            self._audit.record(
                AuditEventType.TOOL_REGISTERED,
                f"Nova ferramenta catalogada: {created.name}",
                {"tool_id": str(created.id), "path": str(created.source_path)},
                uow=uow,
            )
            return
        same_entrypoint = existing.entrypoint is None or existing.entrypoint == discovered.entrypoint
        content_changed = (
            same_entrypoint
            and existing.content_hash is not None
            and discovered.content_hash is not None
            and existing.content_hash != discovered.content_hash
        )
        refreshed_hash = discovered.content_hash if same_entrypoint else None
        updated = replace(
            existing,
            language=discovered.language if existing.language is Language.UNKNOWN else existing.language,
            entrypoint=existing.entrypoint or discovered.entrypoint,
            content_hash=refreshed_hash or existing.content_hash,
            risk_level=existing.risk_level.at_least(risk),
            execution_profile_id=None if content_changed else existing.execution_profile_id,
            last_scanned_at=scanned_at,
            updated_at=scanned_at,
        )
        uow.tools.update(updated)
        counters.updated += 1
        if content_changed:
            counters.content_changed += 1
            self._audit.record(
                AuditEventType.TOOL_CONTENT_CHANGED,
                f"Conteúdo alterado desde a última revisão: {existing.name}",
                {
                    "tool_id": str(existing.id),
                    "profile_revoked": str(existing.execution_profile_id is not None).lower(),
                },
                uow=uow,
            )

    def _new_tool(
        self,
        discovered: DiscoveredTool,
        category: Category | None,
        risk: RiskLevel,
        scanned_at: datetime,
    ) -> Tool:
        manifest = discovered.manifest
        return Tool(
            name=self._display_name(discovered)[:MAX_NAME_LENGTH],
            root_path=discovered.root_path,
            language=discovered.language,
            description=manifest.description if manifest else "",
            category_id=category.id if category else None,
            entrypoint=discovered.entrypoint,
            version=manifest.version if manifest else "",
            content_hash=discovered.content_hash,
            risk_level=risk,
            tags=self._safe_tags(manifest.tags if manifest else ()),
            created_at=scanned_at,
            updated_at=scanned_at,
            last_scanned_at=scanned_at,
            source_path=discovered.source_path,
        )

    @staticmethod
    def _display_name(discovered: DiscoveredTool) -> str:
        manifest_name = discovered.manifest.name.strip() if discovered.manifest else ""
        return manifest_name or discovered.name.strip()

    @staticmethod
    def _resolve_category(discovered: DiscoveredTool, categories: dict[str, Category]) -> Category | None:
        candidates = (
            discovered.manifest.category if discovered.manifest else "",
            discovered.category_hint or "",
        )
        for candidate in candidates:
            slug = candidate.strip().lower()
            if slug in categories:
                return categories[slug]
        return categories.get(UNCATEGORIZED_SLUG)

    @staticmethod
    def _safe_tags(raw_tags: tuple[str, ...]) -> frozenset[str]:
        tags: set[str] = set()
        for raw in raw_tags[:32]:
            try:
                tags.add(normalize_tag(raw))
            except DomainValidationError:
                continue
        return frozenset(tags)

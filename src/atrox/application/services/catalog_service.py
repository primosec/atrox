from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from atrox.application.dto import ManualToolRegistration, ToolDetails, ToolUpdate
from atrox.application.services.audit_service import AuditService
from atrox.application.session import Session
from atrox.application.settings import SettingsStore
from atrox.domain.entities import Category, ExecutionProfile, Tool, normalize_tags
from atrox.domain.errors import DomainValidationError, EntityNotFoundError
from atrox.domain.ports import Clock, FileHasher, FileScanner, ToolQuery, UnitOfWork
from atrox.domain.services import ensure_within
from atrox.domain.value_objects import AuditEventType, ContentHash

RECENT_EXECUTIONS_LIMIT = 10


class CatalogService:
    def __init__(
        self,
        *,
        session: Session,
        scanner: FileScanner,
        hasher: FileHasher,
        settings: SettingsStore,
        clock: Clock,
        audit: AuditService,
    ) -> None:
        self._session = session
        self._scanner = scanner
        self._hasher = hasher
        self._settings = settings
        self._clock = clock
        self._audit = audit

    def search(self, query: ToolQuery | None = None) -> Sequence[Tool]:
        with self._session.unit_of_work() as uow:
            return uow.tools.search(query or ToolQuery())

    def favorites(self, limit: int = 12) -> Sequence[Tool]:
        return self.search(ToolQuery(favorites_only=True, limit=limit))

    def details(self, tool_id: int) -> ToolDetails:
        with self._session.unit_of_work() as uow:
            tool = self._require_tool(uow, tool_id)
            category = uow.categories.get(tool.category_id) if tool.category_id is not None else None
            profile = uow.profiles.get(tool.execution_profile_id) if tool.execution_profile_id is not None else None
            executions = tuple(uow.executions.for_tool(tool_id, RECENT_EXECUTIONS_LIMIT))
            suggested = uow.profiles.get_by_slug(tool.suggested_profile) if tool.suggested_profile else None
            return ToolDetails(
                tool=tool,
                category=category,
                profile=profile,
                recent_executions=executions,
                suggested_profile=suggested,
            )

    def categories(self) -> Sequence[Category]:
        with self._session.unit_of_work() as uow:
            return uow.categories.list()

    def profiles(self) -> Sequence[ExecutionProfile]:
        with self._session.unit_of_work() as uow:
            return uow.profiles.list()

    def tags(self) -> Sequence[str]:
        with self._session.unit_of_work() as uow:
            return uow.tools.list_tags()

    def register(self, registration: ManualToolRegistration) -> Tool:
        root = self._scanner.validate_root(registration.root_path)
        if registration.entrypoint is not None:
            ensure_within(root / registration.entrypoint, root)
        now = self._clock.now()
        tool = Tool(
            name=registration.name.strip(),
            root_path=root,
            language=registration.language,
            description=registration.description.strip(),
            category_id=registration.category_id,
            entrypoint=registration.entrypoint,
            tags=normalize_tags(registration.tags),
            created_at=now,
            updated_at=now,
        )
        with self._session.unit_of_work() as uow:
            stored = uow.tools.add(tool)
            self._audit.record(
                AuditEventType.TOOL_REGISTERED,
                f"Ferramenta cadastrada manualmente: {stored.name}",
                {"tool_id": str(stored.id), "path": str(stored.root_path)},
                uow=uow,
            )
            uow.commit()
            return stored

    def update(self, tool_id: int, update: ToolUpdate) -> Tool:
        with self._session.unit_of_work() as uow:
            tool = self._require_tool(uow, tool_id)
            if update.entrypoint is not None:
                ensure_within(tool.root_path / update.entrypoint, tool.root_path)
            entrypoint_changed = update.entrypoint != tool.entrypoint
            updated = replace(
                tool,
                name=update.name.strip(),
                description=update.description.strip(),
                category_id=update.category_id,
                language=update.language,
                entrypoint=update.entrypoint,
                version=update.version.strip(),
                risk_level=update.risk_level,
                notes=update.notes,
                tags=normalize_tags(update.tags),
                enabled=update.enabled,
                execution_profile_id=None if entrypoint_changed else tool.execution_profile_id,
                content_hash=None if entrypoint_changed else tool.content_hash,
                updated_at=self._clock.now(),
            )
            stored = uow.tools.update(updated)
            self._audit.record(
                AuditEventType.TOOL_UPDATED,
                f"Metadados atualizados: {stored.name}",
                {"tool_id": str(tool_id), "entrypoint_changed": str(entrypoint_changed).lower()},
                uow=uow,
            )
            uow.commit()
            return stored

    def set_favorite(self, tool_id: int, favorite: bool) -> Tool:
        with self._session.unit_of_work() as uow:
            tool = self._require_tool(uow, tool_id)
            stored = uow.tools.update(replace(tool.with_favorite(favorite), updated_at=self._clock.now()))
            uow.commit()
            return stored

    def assign_profile(self, tool_id: int, profile_id: int | None) -> Tool:
        with self._session.unit_of_work() as uow:
            tool = self._require_tool(uow, tool_id)
            profile_slug = "nenhum"
            if profile_id is not None:
                profile = uow.profiles.get(profile_id)
                if profile is None:
                    raise EntityNotFoundError("Perfil de execução", profile_id)
                profile_slug = profile.slug
            reviewed = replace(
                tool.with_profile(profile_id),
                content_hash=self._pin_hash(tool) if profile_id is not None else tool.content_hash,
                updated_at=self._clock.now(),
            )
            stored = uow.tools.update(reviewed)
            self._audit.record(
                AuditEventType.PROFILE_CHANGED,
                f"Perfil de execução alterado: {stored.name}",
                {"tool_id": str(tool_id), "profile": profile_slug, "content_hash": str(stored.content_hash)},
                uow=uow,
            )
            uow.commit()
            return stored

    def remove(self, tool_id: int) -> None:
        with self._session.unit_of_work() as uow:
            tool = self._require_tool(uow, tool_id)
            uow.tools.delete(tool_id)
            self._audit.record(
                AuditEventType.TOOL_UPDATED,
                f"Ferramenta removida do catálogo: {tool.name}",
                {"tool_id": str(tool_id)},
                uow=uow,
            )
            uow.commit()

    def _pin_hash(self, tool: Tool) -> ContentHash:
        entry = tool.entrypoint_path
        if entry is None:
            raise DomainValidationError("Defina o arquivo de entrada antes de associar um perfil de execução")
        max_bytes = self._settings.load().scanner.max_hash_megabytes * 1_024 * 1_024
        content_hash = self._hasher.hash_file(ensure_within(entry, tool.root_path), max_bytes)
        if content_hash is None:
            raise DomainValidationError("Não foi possível calcular o hash do arquivo de entrada")
        return content_hash

    @staticmethod
    def _require_tool(uow: UnitOfWork, tool_id: int) -> Tool:
        tool = uow.tools.get(tool_id)
        if tool is None:
            raise EntityNotFoundError("Ferramenta", tool_id)
        return tool

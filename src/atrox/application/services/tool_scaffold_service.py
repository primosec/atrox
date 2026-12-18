from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from atrox.application.dto import ScaffoldReport, ScaffoldRequest
from atrox.application.scaffold import render_tool_files
from atrox.application.services.audit_service import AuditService
from atrox.application.session import Session
from atrox.domain.entities import (
    MAX_BLUEPRINT_DESCRIPTION_LENGTH,
    MAX_DISPLAY_NAME_LENGTH,
    ToolBlueprint,
    WatchedDirectory,
    display_name_from,
    ensure_folder_name,
    ensure_plain_text,
)
from atrox.domain.errors import DomainValidationError, DuplicateEntityError
from atrox.domain.ports import Clock, FileScanner, ToolScaffoldWriter
from atrox.domain.services import (
    SCAFFOLD_CATEGORIES,
    RiskAssessor,
    category_folder_for,
    resolve_scaffold_category,
    suggested_profile_for,
)
from atrox.domain.value_objects import AuditEventType, SemanticVersion

DEFAULT_DESCRIPTION = "Descreva o que a ferramenta faz, o que ela lê e quais sistemas ela acessa."


class ToolScaffoldService:
    def __init__(
        self,
        *,
        session: Session,
        scanner: FileScanner,
        writer: ToolScaffoldWriter,
        risk_assessor: RiskAssessor,
        clock: Clock,
        audit: AuditService,
        app_version: SemanticVersion,
    ) -> None:
        self._session = session
        self._scanner = scanner
        self._writer = writer
        self._risk = risk_assessor
        self._clock = clock
        self._audit = audit
        self._app_version = app_version

    def create(self, request: ScaffoldRequest) -> ScaffoldReport:
        blueprint = self._blueprint(request)
        with self._session.unit_of_work() as uow:
            directories = tuple(uow.directories.list())
            if uow.tools.find_by_manifest_id(blueprint.identifier) is not None:
                raise DuplicateEntityError("Ferramenta com o identificador", blueprint.identifier)
        root = self._root(request.root, directories)
        taken = self._writer.occupied(root, blueprint.folder_name)
        if taken:
            raise DuplicateEntityError("Pasta de ferramenta com o mesmo nome", taken[0])
        category_folder = category_folder_for(
            SCAFFOLD_CATEGORIES[blueprint.category], self._writer.category_folders(root)
        )
        files = render_tool_files(blueprint)
        location = self._writer.write(root, category_folder, blueprint.folder_name, files)
        self._audit.record(
            AuditEventType.TOOL_SCAFFOLDED,
            "Estrutura de nova ferramenta gerada",
            {"tool_id": str(blueprint.identifier), "path": str(location)},
        )
        return ScaffoldReport(
            blueprint=blueprint,
            location=location,
            root=root,
            risk_level=self._risk.baseline_for(blueprint.category),
            files=tuple(file.path for file in files),
            root_monitored=any(directory.path == root for directory in directories),
            description_pending=blueprint.description == DEFAULT_DESCRIPTION,
        )

    def _blueprint(self, request: ScaffoldRequest) -> ToolBlueprint:
        category = resolve_scaffold_category(request.category)
        folder_name = ensure_folder_name(request.name)
        display_name = request.display_name.strip() or display_name_from(folder_name)
        description = request.description.strip() or DEFAULT_DESCRIPTION
        return ToolBlueprint(
            category=category.slug,
            folder_name=folder_name,
            display_name=ensure_plain_text(display_name, "Nome exibido", MAX_DISPLAY_NAME_LENGTH),
            description=ensure_plain_text(description, "Descrição", MAX_BLUEPRINT_DESCRIPTION_LENGTH),
            suggested_profile=suggested_profile_for(self._risk.baseline_for(category.slug)),
            minimum_atrox_version=self._app_version,
            created_on=self._clock.now().astimezone().date(),
        )

    def _root(self, requested: Path | None, directories: Sequence[WatchedDirectory]) -> Path:
        if requested is None:
            return self._scanner.validate_root(self._single_enabled(directories))
        root = self._scanner.validate_root(requested)
        enclosing = next(
            (
                directory.path
                for directory in directories
                if directory.path != root and root.is_relative_to(directory.path)
            ),
            None,
        )
        if enclosing is not None:
            raise DomainValidationError(
                f"A pasta {root} fica dentro do diretório monitorado {enclosing}. Informe a própria raiz monitorada: "
                "o primeiro nível abaixo dela é a categoria"
            )
        return root

    def _single_enabled(self, directories: Sequence[WatchedDirectory]) -> Path:
        enabled = [directory.path for directory in directories if directory.enabled]
        if not enabled:
            raise DomainValidationError(
                "Nenhum diretório monitorado. Informe a pasta raiz das ferramentas ou adicione um diretório monitorado"
            )
        if len(enabled) > 1:
            listed = ", ".join(str(path) for path in enabled)
            raise DomainValidationError(
                f"Há {len(enabled)} diretórios monitorados ({listed}). Informe qual deles é a pasta raiz"
            )
        return enabled[0]

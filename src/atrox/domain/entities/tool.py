from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path, PurePath

from atrox.domain.entities.parameter import ToolParameter, ensure_parameter_set
from atrox.domain.errors import DomainValidationError
from atrox.domain.value_objects import (
    ContentHash,
    Language,
    OutputFormat,
    RiskLevel,
    SemanticVersion,
    ToolIdentifier,
)

MAX_NAME_LENGTH = 200
MAX_TAGS = 32
MAX_PROFILE_SLUG_LENGTH = 64
_TAG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]{0,39}$")


def normalize_tag(raw: str) -> str:
    tag = raw.strip().lower().replace(" ", "-")
    if not _TAG_PATTERN.fullmatch(tag):
        raise DomainValidationError(f"Tag inválida: {raw!r}")
    return tag


def normalize_tags(raw_tags: Iterable[str]) -> frozenset[str]:
    tags = frozenset(normalize_tag(tag) for tag in raw_tags if tag.strip())
    if len(tags) > MAX_TAGS:
        raise DomainValidationError(f"Limite de {MAX_TAGS} tags por ferramenta excedido")
    return tags


@dataclass(frozen=True, slots=True)
class Tool:
    name: str
    root_path: Path
    language: Language = Language.UNKNOWN
    description: str = ""
    category_id: int | None = None
    entrypoint: PurePath | None = None
    version: str = ""
    content_hash: ContentHash | None = None
    risk_level: RiskLevel = RiskLevel.UNKNOWN
    execution_profile_id: int | None = None
    enabled: bool = True
    favorite: bool = False
    notes: str = ""
    tags: frozenset[str] = field(default_factory=frozenset)
    created_at: datetime | None = None
    updated_at: datetime | None = None
    last_scanned_at: datetime | None = None
    source_path: Path | None = None
    manifest_id: ToolIdentifier | None = None
    suggested_profile: str = ""
    minimum_atrox_version: SemanticVersion | None = None
    parameters: tuple[ToolParameter, ...] = ()
    output_format: OutputFormat | None = None
    profile_approved_at: datetime | None = None
    id: int | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise DomainValidationError("O nome da ferramenta é obrigatório")
        if len(self.name) > MAX_NAME_LENGTH:
            raise DomainValidationError("Nome da ferramenta excede o limite permitido")
        if not self.root_path.is_absolute():
            raise DomainValidationError("O caminho da ferramenta deve ser absoluto")
        if self.entrypoint is not None and (self.entrypoint.is_absolute() or ".." in self.entrypoint.parts):
            raise DomainValidationError("O arquivo de entrada deve ser relativo à raiz da ferramenta")
        if len(self.suggested_profile) > MAX_PROFILE_SLUG_LENGTH:
            raise DomainValidationError("Perfil sugerido excede o limite permitido")
        ensure_parameter_set(self.parameters)
        if self.profile_approved_at is not None and self.execution_profile_id is None:
            raise DomainValidationError("Data de aprovação exige um perfil de execução associado")

    @property
    def entrypoint_path(self) -> Path | None:
        if self.entrypoint is None:
            return None
        return self.root_path / self.entrypoint

    @property
    def is_configured(self) -> bool:
        return self.entrypoint is not None and self.execution_profile_id is not None

    def requires_newer_atrox(self, current: SemanticVersion) -> bool:
        return self.minimum_atrox_version is not None and self.minimum_atrox_version > current

    def with_favorite(self, favorite: bool) -> Tool:
        return replace(self, favorite=favorite)

    def with_tags(self, tags: Iterable[str]) -> Tool:
        return replace(self, tags=normalize_tags(tags))

    def approve_profile(self, profile_id: int, content_hash: ContentHash, approved_at: datetime) -> Tool:
        return replace(
            self,
            execution_profile_id=profile_id,
            content_hash=content_hash,
            profile_approved_at=approved_at,
        )

    def revoke_profile(self) -> Tool:
        return replace(self, execution_profile_id=None, profile_approved_at=None)

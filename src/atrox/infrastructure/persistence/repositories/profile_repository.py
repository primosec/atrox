from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from atrox.domain.entities import ExecutionProfile
from atrox.domain.errors import DomainValidationError, EntityNotFoundError
from atrox.domain.value_objects import IsolationLevel
from atrox.infrastructure.persistence.columns import decode_bool, decode_text_set, encode_bool, encode_text_set
from atrox.infrastructure.persistence.connection import Connection
from atrox.infrastructure.persistence.sql import Row, SqlExecutor

ENTITY_NAME = "Perfil de execução"

_INSERT_PROFILE = """
    INSERT INTO execution_profiles (
        slug, name, description, isolation, allowed_interpreters, network_allowed, timeout_seconds,
        max_output_bytes, enabled
    ) VALUES (
        :slug, :name, :description, :isolation, :allowed_interpreters, :network_allowed, :timeout_seconds,
        :max_output_bytes, :enabled
    )
"""

_UPDATE_PROFILE = """
    UPDATE execution_profiles SET
        slug = :slug, name = :name, description = :description, isolation = :isolation,
        allowed_interpreters = :allowed_interpreters, network_allowed = :network_allowed,
        timeout_seconds = :timeout_seconds, max_output_bytes = :max_output_bytes, enabled = :enabled
    WHERE id = :id
"""


class SqliteExecutionProfileRepository:
    def __init__(self, connection: Connection) -> None:
        self._sql = SqlExecutor(connection, ENTITY_NAME)

    def get(self, profile_id: int) -> ExecutionProfile | None:
        row = self._sql.fetch_one("SELECT * FROM execution_profiles WHERE id = ?", (profile_id,))
        return None if row is None else _profile_from_row(row)

    def get_by_slug(self, slug: str) -> ExecutionProfile | None:
        row = self._sql.fetch_one("SELECT * FROM execution_profiles WHERE slug = ?", (slug,))
        return None if row is None else _profile_from_row(row)

    def list(self) -> Sequence[ExecutionProfile]:
        rows = self._sql.fetch_all("SELECT * FROM execution_profiles ORDER BY id")
        return [_profile_from_row(row) for row in rows]

    def add(self, profile: ExecutionProfile) -> ExecutionProfile:
        if profile.id is not None:
            raise DomainValidationError("Perfil novo não pode ter identificador definido")
        profile_id = self._sql.insert(_INSERT_PROFILE, _profile_parameters(profile), identifier=profile.slug)
        return replace(profile, id=profile_id)

    def update(self, profile: ExecutionProfile) -> ExecutionProfile:
        if profile.id is None:
            raise DomainValidationError("Perfil sem identificador não pode ser atualizado")
        parameters = {**_profile_parameters(profile), "id": profile.id}
        if self._sql.execute(_UPDATE_PROFILE, parameters, identifier=profile.slug) == 0:
            raise EntityNotFoundError(ENTITY_NAME, profile.id)
        return profile


def _profile_parameters(profile: ExecutionProfile) -> dict[str, object]:
    return {
        "slug": profile.slug,
        "name": profile.name,
        "description": profile.description,
        "isolation": profile.isolation.value,
        "allowed_interpreters": encode_text_set(profile.allowed_interpreters),
        "network_allowed": encode_bool(profile.network_allowed),
        "timeout_seconds": profile.timeout_seconds,
        "max_output_bytes": profile.max_output_bytes,
        "enabled": encode_bool(profile.enabled),
    }


def _profile_from_row(row: Row) -> ExecutionProfile:
    return ExecutionProfile(
        id=int(row["id"]),
        slug=str(row["slug"]),
        name=str(row["name"]),
        description=str(row["description"]),
        isolation=IsolationLevel(row["isolation"]),
        allowed_interpreters=decode_text_set(row["allowed_interpreters"]),
        network_allowed=decode_bool(row["network_allowed"]),
        timeout_seconds=int(row["timeout_seconds"]),
        max_output_bytes=int(row["max_output_bytes"]),
        enabled=decode_bool(row["enabled"]),
    )

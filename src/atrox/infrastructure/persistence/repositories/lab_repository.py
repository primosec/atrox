from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from atrox.domain.entities import LabEnvironment
from atrox.domain.errors import DomainValidationError, EntityNotFoundError
from atrox.domain.value_objects import LabPurpose
from atrox.infrastructure.persistence.columns import decode_optional_datetime, encode_optional_datetime
from atrox.infrastructure.persistence.connection import Connection
from atrox.infrastructure.persistence.sql import Row, SqlExecutor

ENTITY_NAME = "Laboratório"

_INSERT_LAB = """
    INSERT INTO lab_environments (name, purpose, domain_name, connection_uri, clean_snapshot, notes, created_at)
    VALUES (:name, :purpose, :domain_name, :connection_uri, :clean_snapshot, :notes, :created_at)
"""


class SqliteLabRepository:
    def __init__(self, connection: Connection) -> None:
        self._sql = SqlExecutor(connection, ENTITY_NAME)

    def get(self, lab_id: int) -> LabEnvironment | None:
        row = self._sql.fetch_one("SELECT * FROM lab_environments WHERE id = ?", (lab_id,))
        return None if row is None else _lab_from_row(row)

    def get_by_name(self, name: str) -> LabEnvironment | None:
        row = self._sql.fetch_one("SELECT * FROM lab_environments WHERE name = ?", (name,))
        return None if row is None else _lab_from_row(row)

    def list(self) -> Sequence[LabEnvironment]:
        rows = self._sql.fetch_all("SELECT * FROM lab_environments ORDER BY name COLLATE NOCASE, id")
        return [_lab_from_row(row) for row in rows]

    def add(self, lab: LabEnvironment) -> LabEnvironment:
        if lab.id is not None:
            raise DomainValidationError("Laboratório novo não pode ter identificador definido")
        lab_id = self._sql.insert(_INSERT_LAB, _lab_parameters(lab), identifier=lab.name)
        return replace(lab, id=lab_id)

    def delete(self, lab_id: int) -> None:
        if self._sql.execute("DELETE FROM lab_environments WHERE id = ?", (lab_id,)) == 0:
            raise EntityNotFoundError(ENTITY_NAME, lab_id)

    def count(self) -> int:
        return int(self._sql.fetch_scalar("SELECT count(*) FROM lab_environments"))


def _lab_parameters(lab: LabEnvironment) -> dict[str, object]:
    return {
        "name": lab.name,
        "purpose": lab.purpose.value,
        "domain_name": lab.domain_name,
        "connection_uri": lab.connection_uri,
        "clean_snapshot": lab.clean_snapshot,
        "notes": lab.notes,
        "created_at": encode_optional_datetime(lab.created_at),
    }


def _lab_from_row(row: Row) -> LabEnvironment:
    return LabEnvironment(
        id=int(row["id"]),
        name=str(row["name"]),
        purpose=LabPurpose(row["purpose"]),
        domain_name=str(row["domain_name"]),
        connection_uri=str(row["connection_uri"]),
        clean_snapshot=str(row["clean_snapshot"]),
        notes=str(row["notes"]),
        created_at=decode_optional_datetime(row["created_at"]),
    )

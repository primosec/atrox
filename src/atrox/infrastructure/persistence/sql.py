from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from typing import Any

from atrox.domain.errors import (
    DatabaseError,
    DatabaseUnavailableError,
    DomainValidationError,
    DuplicateEntityError,
)
from atrox.infrastructure.persistence.connection import (
    DRIVER_ERRORS,
    INTEGRITY_ERRORS,
    OPERATIONAL_ERRORS,
    Connection,
    first_column,
)

Row = Mapping[str, Any]
Parameters = Sequence[object] | Mapping[str, object]

_BUSY_MARKERS = ("locked", "busy")


@contextmanager
def translated_driver_errors(entity: str, identifier: object = None) -> Iterator[None]:
    try:
        yield
    except INTEGRITY_ERRORS as error:
        raise _integrity_error(entity, identifier, error) from error
    except OPERATIONAL_ERRORS as error:
        if any(marker in str(error).lower() for marker in _BUSY_MARKERS):
            raise DatabaseUnavailableError("Banco de dados ocupado por outra operação; tente novamente") from error
        raise DatabaseError(f"Falha de banco de dados ao acessar {entity}") from error
    except DRIVER_ERRORS as error:
        raise DatabaseError(f"Falha de banco de dados ao acessar {entity}") from error


def _integrity_error(entity: str, identifier: object, error: Exception) -> Exception:
    if "UNIQUE" in str(error).upper():
        return DuplicateEntityError(entity, identifier if identifier is not None else "registro informado")
    return DomainValidationError(f"Dados inconsistentes ao gravar {entity}")


class SqlExecutor:
    def __init__(self, connection: Connection, entity: str) -> None:
        self._connection = connection
        self._entity = entity

    def fetch_one(self, sql: str, parameters: Parameters = ()) -> Row | None:
        with translated_driver_errors(self._entity):
            row: Row | None = self._connection.execute(sql, parameters).fetchone()
        return row

    def fetch_all(self, sql: str, parameters: Parameters = ()) -> list[Row]:
        with translated_driver_errors(self._entity):
            rows: list[Row] = self._connection.execute(sql, parameters).fetchall()
        return rows

    def fetch_scalar(self, sql: str, parameters: Parameters = ()) -> Any:
        row = self.fetch_one(sql, parameters)
        return None if row is None else first_column(row)

    def insert(self, sql: str, parameters: Parameters, *, identifier: object = None) -> int:
        with translated_driver_errors(self._entity, identifier):
            cursor = self._connection.execute(sql, parameters)
        if cursor.lastrowid is None:
            raise DatabaseError(f"Falha ao obter o identificador gerado para {self._entity}")
        return cursor.lastrowid

    def execute(self, sql: str, parameters: Parameters = (), *, identifier: object = None) -> int:
        with translated_driver_errors(self._entity, identifier):
            cursor = self._connection.execute(sql, parameters)
        return cursor.rowcount

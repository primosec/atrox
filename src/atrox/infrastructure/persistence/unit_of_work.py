from __future__ import annotations

import contextlib
from collections.abc import Callable
from types import TracebackType
from typing import Self

from atrox.domain.errors import DatabaseError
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
from atrox.infrastructure.persistence.connection import DRIVER_ERRORS, Connection
from atrox.infrastructure.persistence.repositories.audit_repository import SqliteAuditRepository
from atrox.infrastructure.persistence.repositories.category_repository import SqliteCategoryRepository
from atrox.infrastructure.persistence.repositories.directory_repository import SqliteWatchedDirectoryRepository
from atrox.infrastructure.persistence.repositories.execution_repository import SqliteExecutionHistoryRepository
from atrox.infrastructure.persistence.repositories.lab_repository import SqliteLabRepository
from atrox.infrastructure.persistence.repositories.profile_repository import SqliteExecutionProfileRepository
from atrox.infrastructure.persistence.repositories.report_repository import SqliteReportRepository
from atrox.infrastructure.persistence.repositories.settings_repository import SqliteKeyValueRepository
from atrox.infrastructure.persistence.repositories.tool_repository import SqliteToolRepository
from atrox.infrastructure.persistence.sql import translated_driver_errors

ConnectionFactory = Callable[[], Connection]
TRANSACTION_SCOPE = "transação"


class SqliteUnitOfWork:
    tools: ToolRepository
    categories: CategoryRepository
    profiles: ExecutionProfileRepository
    executions: ExecutionHistoryRepository
    labs: LabRepository
    audit: AuditRepository
    reports: ReportRepository
    directories: WatchedDirectoryRepository
    settings: KeyValueRepository

    def __init__(self, connection_factory: ConnectionFactory) -> None:
        self._connection_factory = connection_factory
        self._connection: Connection | None = None

    def __enter__(self) -> Self:
        if self._connection is not None:
            raise DatabaseError("A unidade de trabalho já está em uso")
        connection = self._connection_factory()
        try:
            with translated_driver_errors(TRANSACTION_SCOPE):
                connection.execute("BEGIN")
        except BaseException:
            connection.close()
            raise
        self._connection = connection
        self._bind_repositories(connection)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        connection = self._active_connection()
        self._connection = None
        try:
            if connection.in_transaction:
                with contextlib.suppress(*DRIVER_ERRORS):
                    connection.execute("ROLLBACK")
        finally:
            connection.close()

    def commit(self) -> None:
        self._finish_transaction("COMMIT")

    def rollback(self) -> None:
        self._finish_transaction("ROLLBACK")

    def _finish_transaction(self, statement: str) -> None:
        connection = self._active_connection()
        with translated_driver_errors(TRANSACTION_SCOPE):
            connection.execute(statement)
            connection.execute("BEGIN")

    def _active_connection(self) -> Connection:
        if self._connection is None:
            raise DatabaseError("A unidade de trabalho não está ativa")
        return self._connection

    def _bind_repositories(self, connection: Connection) -> None:
        self.tools = SqliteToolRepository(connection)
        self.categories = SqliteCategoryRepository(connection)
        self.profiles = SqliteExecutionProfileRepository(connection)
        self.executions = SqliteExecutionHistoryRepository(connection)
        self.labs = SqliteLabRepository(connection)
        self.audit = SqliteAuditRepository(connection)
        self.reports = SqliteReportRepository(connection)
        self.directories = SqliteWatchedDirectoryRepository(connection)
        self.settings = SqliteKeyValueRepository(connection)

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime

from atrox.domain.entities import ExecutionRecord
from atrox.domain.errors import DomainValidationError, EntityNotFoundError
from atrox.domain.value_objects import ExecutionStatus, ResultStatus
from atrox.infrastructure.persistence.columns import (
    clamp_page_size,
    decode_bool,
    decode_datetime,
    decode_optional_datetime,
    decode_optional_path,
    encode_bool,
    encode_datetime,
    encode_optional_datetime,
    encode_optional_path,
)
from atrox.infrastructure.persistence.connection import Connection
from atrox.infrastructure.persistence.result_codec import decode_result_fields, encode_result_fields
from atrox.infrastructure.persistence.sql import Row, SqlExecutor

ENTITY_NAME = "Execução"
INTERRUPTED_STATUS = ExecutionStatus.FAILED

_INSERT_EXECUTION = """
    INSERT INTO execution_history (
        tool_id, profile_id, command_summary, status, exit_code, log_path, environment_id, started_at, finished_at,
        result_status, result_fields, result_truncated
    ) VALUES (
        :tool_id, :profile_id, :command_summary, :status, :exit_code, :log_path, :environment_id, :started_at,
        :finished_at, :result_status, :result_fields, :result_truncated
    )
"""

_UPDATE_EXECUTION = """
    UPDATE execution_history SET
        tool_id = :tool_id, profile_id = :profile_id, command_summary = :command_summary, status = :status,
        exit_code = :exit_code, log_path = :log_path, environment_id = :environment_id,
        started_at = :started_at, finished_at = :finished_at, result_status = :result_status,
        result_fields = :result_fields, result_truncated = :result_truncated
    WHERE id = :id
"""

_MARK_INTERRUPTED = """
    UPDATE execution_history
    SET status = :interrupted, finished_at = :finished_at
    WHERE status = :running
"""


class SqliteExecutionHistoryRepository:
    def __init__(self, connection: Connection) -> None:
        self._sql = SqlExecutor(connection, ENTITY_NAME)

    def get(self, execution_id: int) -> ExecutionRecord | None:
        row = self._sql.fetch_one("SELECT * FROM execution_history WHERE id = ?", (execution_id,))
        return None if row is None else _record_from_row(row)

    def add(self, record: ExecutionRecord) -> ExecutionRecord:
        if record.id is not None:
            raise DomainValidationError("Execução nova não pode ter identificador definido")
        execution_id = self._sql.insert(_INSERT_EXECUTION, _record_parameters(record))
        return replace(record, id=execution_id)

    def update(self, record: ExecutionRecord) -> ExecutionRecord:
        if record.id is None:
            raise DomainValidationError("Execução sem identificador não pode ser atualizada")
        parameters = {**_record_parameters(record), "id": record.id}
        if self._sql.execute(_UPDATE_EXECUTION, parameters, identifier=record.id) == 0:
            raise EntityNotFoundError(ENTITY_NAME, record.id)
        return record

    def recent(self, limit: int) -> Sequence[ExecutionRecord]:
        rows = self._sql.fetch_all(
            "SELECT * FROM execution_history ORDER BY started_at DESC, id DESC LIMIT ?",
            (clamp_page_size(limit),),
        )
        return [_record_from_row(row) for row in rows]

    def count_running(self) -> int:
        row = self._sql.fetch_one(
            "SELECT COUNT(*) AS total FROM execution_history WHERE status = ?",
            (ExecutionStatus.RUNNING.value,),
        )
        return int(row["total"]) if row is not None else 0

    def for_tool(self, tool_id: int, limit: int) -> Sequence[ExecutionRecord]:
        rows = self._sql.fetch_all(
            "SELECT * FROM execution_history WHERE tool_id = ? ORDER BY started_at DESC, id DESC LIMIT ?",
            (tool_id, clamp_page_size(limit)),
        )
        return [_record_from_row(row) for row in rows]

    def mark_interrupted(self, finished_at: datetime) -> int:
        return self._sql.execute(
            _MARK_INTERRUPTED,
            {
                "interrupted": INTERRUPTED_STATUS.value,
                "finished_at": encode_datetime(finished_at),
                "running": ExecutionStatus.RUNNING.value,
            },
        )


def _record_parameters(record: ExecutionRecord) -> dict[str, object]:
    return {
        "tool_id": record.tool_id,
        "profile_id": record.profile_id,
        "command_summary": record.command_summary,
        "status": record.status.value,
        "exit_code": record.exit_code,
        "log_path": encode_optional_path(record.log_path),
        "environment_id": record.environment_id,
        "started_at": encode_datetime(record.started_at),
        "finished_at": encode_optional_datetime(record.finished_at),
        "result_status": record.result_status.value,
        "result_fields": encode_result_fields(record.result_fields),
        "result_truncated": encode_bool(record.result_truncated),
    }


def _record_from_row(row: Row) -> ExecutionRecord:
    return ExecutionRecord(
        id=int(row["id"]),
        tool_id=int(row["tool_id"]),
        profile_id=int(row["profile_id"]),
        command_summary=str(row["command_summary"]),
        status=ExecutionStatus(row["status"]),
        exit_code=row["exit_code"],
        log_path=decode_optional_path(row["log_path"]),
        environment_id=row["environment_id"],
        started_at=decode_datetime(row["started_at"]),
        finished_at=decode_optional_datetime(row["finished_at"]),
        result_status=ResultStatus(row["result_status"]),
        result_fields=decode_result_fields(row["result_fields"]),
        result_truncated=decode_bool(row["result_truncated"]),
    )

from __future__ import annotations

from dataclasses import replace

import pytest

from atrox.domain.entities import ExecutionProfile, ResultField, Tool
from atrox.domain.errors import DomainValidationError, EntityNotFoundError
from atrox.domain.ports import UnitOfWork
from atrox.domain.value_objects import ExecutionStatus, ResultStatus
from tests.integration.persistence.persistence_support import at, make_execution, make_lab, make_profile, make_tool

pytestmark = pytest.mark.integration


@pytest.fixture
def tool(uow: UnitOfWork) -> Tool:
    return uow.tools.add(make_tool())


@pytest.fixture
def profile(uow: UnitOfWork) -> ExecutionProfile:
    return uow.profiles.add(make_profile())


def ids(tool: Tool, profile: ExecutionProfile) -> tuple[int, int]:
    assert tool.id is not None
    assert profile.id is not None
    return tool.id, profile.id


def test_add_and_get_round_trip(uow: UnitOfWork, tool: Tool, profile: ExecutionProfile) -> None:
    record = make_execution(*ids(tool, profile))

    stored = uow.executions.add(record)

    assert stored.id is not None
    assert uow.executions.get(stored.id) == stored
    assert uow.executions.get(404) is None


def test_add_rejects_identifier_and_unknown_references(uow: UnitOfWork, tool: Tool, profile: ExecutionProfile) -> None:
    tool_id, profile_id = ids(tool, profile)
    with pytest.raises(DomainValidationError):
        uow.executions.add(replace(make_execution(tool_id, profile_id), id=1))
    with pytest.raises(DomainValidationError):
        uow.executions.add(make_execution(tool_id + 100, profile_id))


def test_update_finishes_execution(uow: UnitOfWork, tool: Tool, profile: ExecutionProfile) -> None:
    running = uow.executions.add(make_execution(*ids(tool, profile), status=ExecutionStatus.RUNNING))
    finished = replace(running, status=ExecutionStatus.FAILED, exit_code=2, finished_at=at(5))

    uow.executions.update(finished)

    assert uow.executions.get(running.id or 0) == finished


def test_update_requires_existing_identifier(uow: UnitOfWork, tool: Tool, profile: ExecutionProfile) -> None:
    record = make_execution(*ids(tool, profile))
    with pytest.raises(DomainValidationError):
        uow.executions.update(record)
    with pytest.raises(EntityNotFoundError):
        uow.executions.update(replace(record, id=404))


def test_recent_and_for_tool_order_by_start_descending(uow: UnitOfWork, tool: Tool, profile: ExecutionProfile) -> None:
    tool_id, profile_id = ids(tool, profile)
    other_tool = uow.tools.add(make_tool("other"))
    first = uow.executions.add(make_execution(tool_id, profile_id, started_minute=1))
    second = uow.executions.add(make_execution(other_tool.id or 0, profile_id, started_minute=2))
    third = uow.executions.add(make_execution(tool_id, profile_id, started_minute=3))

    assert [record.id for record in uow.executions.recent(10)] == [third.id, second.id, first.id]
    assert [record.id for record in uow.executions.recent(2)] == [third.id, second.id]
    assert [record.id for record in uow.executions.for_tool(tool_id, 10)] == [third.id, first.id]


def test_mark_interrupted_fails_only_running_records(uow: UnitOfWork, tool: Tool, profile: ExecutionProfile) -> None:
    tool_id, profile_id = ids(tool, profile)
    running = uow.executions.add(make_execution(tool_id, profile_id, status=ExecutionStatus.RUNNING))
    done = uow.executions.add(make_execution(tool_id, profile_id, started_minute=1))

    changed = uow.executions.mark_interrupted(at(30))

    interrupted = uow.executions.get(running.id or 0)
    assert changed == 1
    assert interrupted is not None
    assert interrupted.status is ExecutionStatus.FAILED
    assert interrupted.finished_at == at(30)
    assert uow.executions.get(done.id or 0) == done
    assert uow.executions.mark_interrupted(at(31)) == 0


def test_deleting_tool_cascades_history(uow: UnitOfWork, tool: Tool, profile: ExecutionProfile) -> None:
    stored = uow.executions.add(make_execution(*ids(tool, profile)))

    uow.tools.delete(tool.id or 0)

    assert uow.executions.get(stored.id or 0) is None


def test_deleting_lab_clears_environment_reference(uow: UnitOfWork, tool: Tool, profile: ExecutionProfile) -> None:
    lab = uow.labs.add(make_lab())
    stored = uow.executions.add(make_execution(*ids(tool, profile), environment_id=lab.id))

    uow.labs.delete(lab.id or 0)

    reloaded = uow.executions.get(stored.id or 0)
    assert reloaded is not None
    assert reloaded.environment_id is None


@pytest.mark.parametrize("status", list(ExecutionStatus))
def test_every_status_is_accepted_by_schema(
    uow: UnitOfWork, tool: Tool, profile: ExecutionProfile, status: ExecutionStatus
) -> None:
    stored = uow.executions.add(make_execution(*ids(tool, profile), status=status))

    reloaded = uow.executions.get(stored.id or 0)

    assert reloaded is not None
    assert reloaded.status is status


def test_structured_result_round_trips_in_order(uow: UnitOfWork, tool: Tool, profile: ExecutionProfile) -> None:
    fields = (ResultField("SHA-256", "e3b0c442"), ResultField("Comparação", "confere"), ResultField("A", '"x"'))
    record = replace(
        make_execution(*ids(tool, profile)),
        result_status=ResultStatus.CAPTURED,
        result_fields=fields,
        result_truncated=True,
    )

    stored = uow.executions.add(record)
    loaded = uow.executions.get(stored.id or 0)

    assert loaded is not None
    assert (loaded.result_status, loaded.result_fields, loaded.result_truncated) == (
        ResultStatus.CAPTURED,
        fields,
        True,
    )


def test_execution_without_declared_output_defaults_to_not_declared(
    uow: UnitOfWork, tool: Tool, profile: ExecutionProfile
) -> None:
    stored = uow.executions.add(make_execution(*ids(tool, profile)))

    loaded = uow.executions.get(stored.id or 0)

    assert loaded is not None
    assert (loaded.result_status, loaded.result_fields, loaded.result_truncated) == (
        ResultStatus.NOT_DECLARED,
        (),
        False,
    )

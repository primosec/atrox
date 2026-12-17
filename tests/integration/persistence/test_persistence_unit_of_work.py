from __future__ import annotations

import pytest

from atrox.domain.errors import DatabaseError, DatabaseUnavailableError
from atrox.domain.ports import Database
from tests.integration.persistence.persistence_support import make_category

pytestmark = pytest.mark.integration


class ExpectedFailureError(Exception):
    pass


def category_count(database: Database) -> int:
    with database.unit_of_work() as uow:
        return len(uow.categories.list())


def test_commit_persists_changes(database: Database) -> None:
    with database.unit_of_work() as uow:
        uow.categories.add(make_category())
        uow.commit()

    assert category_count(database) == 1


def test_exit_without_commit_rolls_back(database: Database) -> None:
    with database.unit_of_work() as uow:
        uow.categories.add(make_category())

    assert category_count(database) == 0


def test_exception_rolls_back_and_propagates(database: Database) -> None:
    with pytest.raises(ExpectedFailureError), database.unit_of_work() as uow:
        uow.categories.add(make_category())
        raise ExpectedFailureError

    assert category_count(database) == 0


def test_explicit_rollback_discards_pending_work(database: Database) -> None:
    with database.unit_of_work() as uow:
        uow.categories.add(make_category("first", "First"))
        uow.rollback()
        uow.categories.add(make_category("second", "Second"))
        uow.commit()

    with database.unit_of_work() as uow:
        assert [category.slug for category in uow.categories.list()] == ["second"]


def test_work_after_commit_needs_another_commit(database: Database) -> None:
    with database.unit_of_work() as uow:
        uow.categories.add(make_category("first", "First"))
        uow.commit()
        uow.categories.add(make_category("second", "Second"))

    assert category_count(database) == 1


def test_uncommitted_changes_are_invisible_to_other_units(database: Database) -> None:
    with database.unit_of_work() as writer:
        writer.categories.add(make_category())
        assert category_count(database) == 0
        writer.commit()
        assert category_count(database) == 1


def test_repositories_are_unusable_after_exit(database: Database) -> None:
    with database.unit_of_work() as uow:
        repository = uow.categories

    with pytest.raises(DatabaseError):
        repository.list()


def test_unit_of_work_cannot_be_entered_twice(database: Database) -> None:
    unit = database.unit_of_work()
    with unit, pytest.raises(DatabaseError), unit:
        pass


def test_commit_outside_context_is_rejected(database: Database) -> None:
    with pytest.raises(DatabaseError):
        database.unit_of_work().commit()


def test_closed_database_refuses_new_units(database: Database) -> None:
    database.close()

    with pytest.raises(DatabaseUnavailableError):
        database.unit_of_work()

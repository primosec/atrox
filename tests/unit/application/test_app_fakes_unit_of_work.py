from __future__ import annotations

from pathlib import Path

import pytest

from atrox.domain.entities import Category
from atrox.domain.errors import DuplicateEntityError
from tests.fakes import InMemoryStorage, InMemoryUnitOfWork, make_tool


@pytest.fixture
def storage() -> InMemoryStorage:
    return InMemoryStorage()


def test_committed_changes_are_visible_to_next_unit(storage: InMemoryStorage) -> None:
    with InMemoryUnitOfWork(storage) as uow:
        uow.categories.add(Category("recon", "Recon"))
        uow.commit()

    with InMemoryUnitOfWork(storage) as uow:
        assert uow.categories.get_by_slug("recon") is not None


def test_uncommitted_changes_are_discarded_on_exit(storage: InMemoryStorage) -> None:
    with InMemoryUnitOfWork(storage) as uow:
        uow.categories.add(Category("recon", "Recon"))

    with InMemoryUnitOfWork(storage) as uow:
        assert uow.categories.list() == ()


def test_rollback_discards_pending_changes_but_keeps_committed(storage: InMemoryStorage) -> None:
    with InMemoryUnitOfWork(storage) as uow:
        uow.categories.add(Category("recon", "Recon"))
        uow.commit()
        uow.categories.add(Category("malware", "Malware"))
        uow.rollback()

        assert [category.slug for category in uow.categories.list()] == ["recon"]


def test_tool_repository_enforces_unique_source(storage: InMemoryStorage, tmp_path: Path) -> None:
    with InMemoryUnitOfWork(storage) as uow:
        uow.tools.add(make_tool(tmp_path))

        with pytest.raises(DuplicateEntityError):
            uow.tools.add(make_tool(tmp_path, name="other"))

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from atrox.domain.ports import Database, UnitOfWork
from atrox.infrastructure.persistence.gateway import SqliteDatabaseGateway


@pytest.fixture
def database_path(tmp_path: Path) -> Path:
    return tmp_path / "data" / "atrox.db"


@pytest.fixture
def database(database_path: Path) -> Iterator[Database]:
    created = SqliteDatabaseGateway(database_path).create(None)
    yield created
    created.close()


@pytest.fixture
def uow(database: Database) -> Iterator[UnitOfWork]:
    with database.unit_of_work() as active:
        yield active

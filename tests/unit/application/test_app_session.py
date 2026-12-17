from __future__ import annotations

import pytest

from atrox.application.session import Session, SessionState
from atrox.domain.errors import NotAuthenticatedError
from tests.fakes import InMemoryDatabase, InMemoryStorage


@pytest.fixture
def session() -> Session:
    return Session()


@pytest.fixture
def database() -> InMemoryDatabase:
    return InMemoryDatabase(InMemoryStorage())


def test_new_session_is_closed(session: Session) -> None:
    assert session.state is SessionState.CLOSED
    assert not session.is_open
    assert not session.is_locked


def test_closed_session_denies_database_access(session: Session) -> None:
    with pytest.raises(NotAuthenticatedError):
        session.unit_of_work()


@pytest.mark.parametrize("action", ["lock", "unlock"])
def test_closed_session_cannot_lock_or_unlock(session: Session, action: str) -> None:
    with pytest.raises(NotAuthenticatedError):
        getattr(session, action)()


def test_open_activates_session(session: Session, database: InMemoryDatabase) -> None:
    session.open(database)

    assert session.state is SessionState.ACTIVE
    assert session.database is database


def test_lock_and_unlock_toggle_state(session: Session, database: InMemoryDatabase) -> None:
    session.open(database)

    session.lock()
    locked_state = session.state
    session.unlock()

    assert locked_state is SessionState.LOCKED
    assert session.state is SessionState.ACTIVE


def test_locked_session_is_still_open(session: Session, database: InMemoryDatabase) -> None:
    session.open(database)

    session.lock()

    assert session.is_open
    assert session.is_locked


def test_close_closes_database_and_resets_state(session: Session, database: InMemoryDatabase) -> None:
    session.open(database)

    session.close()

    assert database.closed
    assert session.state is SessionState.CLOSED
    with pytest.raises(NotAuthenticatedError):
        _ = session.database


def test_open_replaces_and_closes_previous_database(session: Session, database: InMemoryDatabase) -> None:
    replacement = InMemoryDatabase(InMemoryStorage())
    session.open(database)

    session.open(replacement)

    assert database.closed
    assert not replacement.closed
    assert session.database is replacement


def test_close_is_idempotent(session: Session) -> None:
    session.close()
    session.close()

    assert session.state is SessionState.CLOSED

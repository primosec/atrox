from __future__ import annotations

import threading
from enum import StrEnum

from atrox.domain.errors import NotAuthenticatedError
from atrox.domain.ports import Database, UnitOfWork


class SessionState(StrEnum):
    CLOSED = "closed"
    ACTIVE = "active"
    LOCKED = "locked"


class Session:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._database: Database | None = None
        self._state = SessionState.CLOSED

    @property
    def state(self) -> SessionState:
        return self._state

    @property
    def is_open(self) -> bool:
        return self._state is not SessionState.CLOSED

    @property
    def is_locked(self) -> bool:
        return self._state is SessionState.LOCKED

    @property
    def database(self) -> Database:
        with self._lock:
            if self._database is None:
                raise NotAuthenticatedError()
            return self._database

    def unit_of_work(self) -> UnitOfWork:
        return self.database.unit_of_work()

    def open(self, database: Database) -> None:
        with self._lock:
            if self._database is not None:
                self._database.close()
            self._database = database
            self._state = SessionState.ACTIVE

    def lock(self) -> None:
        with self._lock:
            if self._database is None:
                raise NotAuthenticatedError()
            self._state = SessionState.LOCKED

    def unlock(self) -> None:
        with self._lock:
            if self._database is None:
                raise NotAuthenticatedError()
            self._state = SessionState.ACTIVE

    def close(self) -> None:
        with self._lock:
            if self._database is not None:
                self._database.close()
            self._database = None
            self._state = SessionState.CLOSED

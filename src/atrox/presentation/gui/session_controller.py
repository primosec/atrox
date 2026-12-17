from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from atrox.domain.errors import AccountLockedError, InvalidCredentialsError
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.feedback import LOGGER, describe_error

GENERIC_UNLOCK_FAILURE = "Não foi possível desbloquear. Verifique a senha e tente novamente."


class SessionController(QObject):
    locked = Signal()
    unlocked = Signal()
    unlock_failed = Signal(str)
    lockout_started = Signal(int)

    def __init__(self, context: GuiContext, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._context = context
        self._locked = False

    @property
    def is_locked(self) -> bool:
        return self._locked

    def lock(self) -> None:
        if self._locked:
            return
        self._locked = True
        self.locked.emit()
        self._context.tasks.run(self._context.container.auth.lock, on_error=self._log_lock_failure)

    def unlock(self, password: str) -> None:
        if not self._locked:
            return
        self._context.tasks.run(
            lambda: self._context.container.auth.unlock(password),
            on_success=lambda _: self._finish_unlock(),
            on_error=self._on_unlock_error,
        )

    def _finish_unlock(self) -> None:
        self._locked = False
        self.unlocked.emit()

    def _on_unlock_error(self, error: BaseException) -> None:
        if isinstance(error, AccountLockedError):
            self.lockout_started.emit(error.retry_after_seconds)
            return
        if isinstance(error, InvalidCredentialsError):
            self.unlock_failed.emit(GENERIC_UNLOCK_FAILURE)
            return
        self.unlock_failed.emit(describe_error(error))

    @staticmethod
    def _log_lock_failure(error: BaseException) -> None:
        LOGGER.warning("Falha ao registrar o bloqueio da sessão: %s", describe_error(error))

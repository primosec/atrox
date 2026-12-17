from __future__ import annotations

import sys

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QTimer, Signal

if sys.version_info >= (3, 12):
    from typing import override
else:
    from typing_extensions import override

MILLISECONDS_PER_MINUTE = 60_000
ACTIVITY_EVENTS: frozenset[QEvent.Type] = frozenset(
    {
        QEvent.Type.KeyPress,
        QEvent.Type.MouseButtonPress,
        QEvent.Type.MouseMove,
        QEvent.Type.Wheel,
        QEvent.Type.TouchBegin,
    }
)


class IdleGuard(QObject):
    idle = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._interval_ms = 0
        self._suspended = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.idle)

    @property
    def armed(self) -> bool:
        return self._timer.isActive()

    @property
    def interval_ms(self) -> int:
        return self._interval_ms

    def install(self, application: QCoreApplication) -> None:
        application.installEventFilter(self)
        self._restart()

    def uninstall(self, application: QCoreApplication) -> None:
        application.removeEventFilter(self)
        self._timer.stop()

    def set_timeout_minutes(self, minutes: int) -> None:
        self._interval_ms = max(minutes, 0) * MILLISECONDS_PER_MINUTE
        self._restart()

    def suspend(self) -> None:
        self._suspended = True
        self._timer.stop()

    def resume(self) -> None:
        self._suspended = False
        self._restart()

    @override
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() in ACTIVITY_EVENTS:
            self._restart()
        return False

    def _restart(self) -> None:
        if self._suspended or self._interval_ms <= 0:
            self._timer.stop()
            return
        self._timer.start(self._interval_ms)

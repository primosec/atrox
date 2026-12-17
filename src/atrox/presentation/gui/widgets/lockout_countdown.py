from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal

TICK_MILLISECONDS = 1_000


class LockoutCountdown(QObject):
    ticked = Signal(int)
    expired = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._remaining = 0
        self._timer = QTimer(self)
        self._timer.setInterval(TICK_MILLISECONDS)
        self._timer.timeout.connect(self._tick)

    @property
    def active(self) -> bool:
        return self._remaining > 0

    @property
    def remaining(self) -> int:
        return self._remaining

    def start(self, seconds: int) -> None:
        self._remaining = max(seconds, 0)
        if self._remaining == 0:
            self._timer.stop()
            self.expired.emit()
            return
        self.ticked.emit(self._remaining)
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()
        self._remaining = 0

    def _tick(self) -> None:
        self._remaining -= 1
        if self._remaining <= 0:
            self.stop()
            self.expired.emit()
            return
        self.ticked.emit(self._remaining)

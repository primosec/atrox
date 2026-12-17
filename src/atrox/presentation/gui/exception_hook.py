from __future__ import annotations

import logging
import sys
from types import TracebackType

LOGGER = logging.getLogger("atrox.gui")


def log_unhandled_exception(
    exception_type: type[BaseException],
    exception: BaseException,
    traceback: TracebackType | None,
) -> None:
    if issubclass(exception_type, KeyboardInterrupt):
        sys.__excepthook__(exception_type, exception, traceback)
        return
    LOGGER.critical("Exceção não tratada na interface", exc_info=(exception_type, exception, traceback))


def install_exception_hook() -> None:
    sys.excepthook = log_unhandled_exception

from __future__ import annotations

import ctypes
import os
import sys
from collections.abc import Callable

ElevationProbe = Callable[[], bool]


def posix_is_elevated() -> bool:
    if sys.platform == "win32":
        return False
    return os.geteuid() == 0


def windows_is_elevated() -> bool:
    windll = getattr(ctypes, "windll", None)
    if windll is None:
        return False
    try:
        return bool(windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def probe_for_current_platform() -> ElevationProbe:
    if sys.platform == "win32":
        return windows_is_elevated
    return posix_is_elevated


class SystemPrivilegeInspector:
    def __init__(self, probe: ElevationProbe | None = None) -> None:
        self._probe = probe or probe_for_current_platform()

    def is_elevated(self) -> bool:
        return self._probe()

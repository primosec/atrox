from __future__ import annotations

import contextlib
import os
import subprocess
from pathlib import PureWindowsPath

from atrox.infrastructure.process.spawn import SpawnOptions, run_captured

CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_NO_WINDOW = 0x08000000
CTRL_BREAK_EVENT = 1
DEFAULT_GRACE_SECONDS = 3.0
TASKKILL_TIMEOUT_SECONDS = 15.0
DEFAULT_SYSTEM_ROOT = r"C:\Windows"


class WindowsProcessControl:
    def __init__(self, grace_seconds: float = DEFAULT_GRACE_SECONDS) -> None:
        self._grace_seconds = grace_seconds

    def spawn_options(self) -> SpawnOptions:
        return SpawnOptions(creation_flags=CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW)

    def harden(self, pid: int) -> None:
        pass

    def terminate_tree(self, process: subprocess.Popen[bytes]) -> None:
        with contextlib.suppress(OSError, ValueError):
            process.send_signal(CTRL_BREAK_EVENT)
        with contextlib.suppress(subprocess.TimeoutExpired):
            process.wait(timeout=self._grace_seconds)
        self._kill_tree(process.pid)
        with contextlib.suppress(OSError):
            process.kill()
        process.wait()

    def _kill_tree(self, pid: int) -> None:
        argv = (str(taskkill_path()), "/T", "/F", "/PID", str(pid))
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            run_captured(
                argv,
                environment=dict(os.environ),
                timeout_seconds=TASKKILL_TIMEOUT_SECONDS,
                options=SpawnOptions(creation_flags=CREATE_NO_WINDOW),
            )


def taskkill_path() -> PureWindowsPath:
    system_root = PureWindowsPath(os.environ.get("SYSTEMROOT", DEFAULT_SYSTEM_ROOT))
    if not system_root.is_absolute():
        system_root = PureWindowsPath(DEFAULT_SYSTEM_ROOT)
    return system_root / "System32" / "taskkill.exe"

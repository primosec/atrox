from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys

from atrox.infrastructure.process.spawn import SpawnOptions

if sys.platform == "linux":
    import resource

DEFAULT_GRACE_SECONDS = 3.0


class PosixProcessControl:
    def __init__(self, grace_seconds: float = DEFAULT_GRACE_SECONDS) -> None:
        self._grace_seconds = grace_seconds

    def spawn_options(self) -> SpawnOptions:
        return SpawnOptions(start_new_session=True)

    def harden(self, pid: int) -> None:
        if sys.platform == "linux":
            with contextlib.suppress(OSError, ValueError):
                resource.prlimit(pid, resource.RLIMIT_CORE, (0, 0))

    def terminate_tree(self, process: subprocess.Popen[bytes]) -> None:
        _signal_group(process.pid, signal.SIGTERM)
        with contextlib.suppress(subprocess.TimeoutExpired):
            process.wait(timeout=self._grace_seconds)
        _signal_group(process.pid, signal.SIGKILL)
        process.wait()


def _signal_group(process_group: int, signal_number: signal.Signals) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(process_group, signal_number)

from __future__ import annotations

import subprocess
from typing import Protocol

from atrox.infrastructure.process.spawn import SpawnOptions


class ProcessControl(Protocol):
    def spawn_options(self) -> SpawnOptions: ...

    def harden(self, pid: int) -> None: ...

    def terminate_tree(self, process: subprocess.Popen[bytes]) -> None: ...

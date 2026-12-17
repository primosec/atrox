from __future__ import annotations

import os

from atrox.infrastructure.process.posix_process_control import PosixProcessControl
from atrox.infrastructure.process.process_control import ProcessControl
from atrox.infrastructure.process.windows_process_control import WindowsProcessControl


def create_process_control(platform_name: str = os.name) -> ProcessControl:
    if platform_name == "nt":
        return WindowsProcessControl()
    return PosixProcessControl()

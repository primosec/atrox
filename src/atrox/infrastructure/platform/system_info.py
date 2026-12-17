from __future__ import annotations

import platform
import sys
from dataclasses import dataclass
from typing import Literal

OsFamily = Literal["linux", "windows", "other"]
UNKNOWN_ARCHITECTURE = "desconhecida"


@dataclass(frozen=True, slots=True)
class SystemInfo:
    os_name: str
    os_family: OsFamily
    architecture: str
    python_version: str

    @property
    def is_linux(self) -> bool:
        return self.os_family == "linux"

    @property
    def is_windows(self) -> bool:
        return self.os_family == "windows"


def detect_os_family(platform_name: str = sys.platform) -> OsFamily:
    if platform_name.startswith("linux"):
        return "linux"
    if platform_name == "win32":
        return "windows"
    return "other"


def detect_system() -> SystemInfo:
    return SystemInfo(
        os_name=f"{platform.system()} {platform.release()}".strip(),
        os_family=detect_os_family(),
        architecture=platform.machine().lower() or UNKNOWN_ARCHITECTURE,
        python_version=platform.python_version(),
    )

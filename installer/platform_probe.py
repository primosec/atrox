from __future__ import annotations

import ctypes
import os
import platform
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from installer.models import OsFamily

OS_RELEASE_PATH = Path("/etc/os-release")
DISPLAY_VARIABLES = ("WAYLAND_DISPLAY", "DISPLAY")
SUPPORTED_ARCHITECTURES = frozenset({"x86_64"})

_ARCHITECTURE_ALIASES: dict[str, str] = {
    "amd64": "x86_64",
    "x64": "x86_64",
    "arm64": "aarch64",
}


@dataclass(frozen=True, slots=True)
class PlatformInfo:
    os_family: OsFamily
    os_name: str
    architecture: str
    python_version: tuple[int, int, int]
    python_executable: Path
    has_display: bool
    is_elevated: bool

    @property
    def python_version_text(self) -> str:
        return ".".join(str(part) for part in self.python_version)

    @property
    def is_supported_architecture(self) -> bool:
        return self.architecture in SUPPORTED_ARCHITECTURES


def detect_os_family(system_name: str) -> OsFamily:
    normalized = system_name.strip().lower()
    if normalized == "linux":
        return OsFamily.LINUX
    if normalized == "windows":
        return OsFamily.WINDOWS
    return OsFamily.OTHER


def normalize_architecture(machine: str) -> str:
    normalized = machine.strip().lower()
    return _ARCHITECTURE_ALIASES.get(normalized, normalized or "desconhecida")


def parse_os_release(content: str) -> dict[str, str]:
    entries: dict[str, str] = {}
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        entries[key.strip()] = _unquote(value.strip())
    return entries


def read_distribution_name(path: Path = OS_RELEASE_PATH) -> str:
    try:
        entries = parse_os_release(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return OsFamily.LINUX.label
    return entries.get("PRETTY_NAME") or entries.get("NAME") or OsFamily.LINUX.label


def has_graphical_display(os_family: OsFamily, environ: Mapping[str, str]) -> bool:
    if os_family is not OsFamily.LINUX:
        return True
    return any(environ.get(variable, "").strip() for variable in DISPLAY_VARIABLES)


def is_elevated() -> bool:
    if sys.platform == "win32":
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except OSError:
            return False
    return os.geteuid() == 0


def describe_operating_system(os_family: OsFamily) -> str:
    if os_family is OsFamily.LINUX:
        return read_distribution_name()
    if os_family is OsFamily.WINDOWS:
        return f"Windows {platform.release()}".strip()
    return platform.system() or "desconhecido"


def probe_platform(environ: Mapping[str, str] | None = None) -> PlatformInfo:
    variables = os.environ if environ is None else environ
    os_family = detect_os_family(platform.system())
    major, minor, micro = sys.version_info[:3]
    return PlatformInfo(
        os_family=os_family,
        os_name=describe_operating_system(os_family),
        architecture=normalize_architecture(platform.machine()),
        python_version=(major, minor, micro),
        python_executable=Path(sys.executable),
        has_display=has_graphical_display(os_family, variables),
        is_elevated=is_elevated(),
    )


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        return value[1:-1]
    return value

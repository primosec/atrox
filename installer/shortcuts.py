from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from installer.models import OsFamily

DESKTOP_ENTRY_NAME = "atrox.desktop"
WINDOWS_MENU_FOLDER = "ATROX"
WINDOWS_LAUNCHER_NAME = "ATROX.cmd"
SHORTCUT_FILE_MODE = 0o644

_DESKTOP_EXEC_RESERVED = frozenset({'"', "`", "$", "\\"})


def quote_desktop_exec_argument(value: str) -> str:
    escaped = "".join(f"\\{character}" if character in _DESKTOP_EXEC_RESERVED else character for character in value)
    quoted = f'"{escaped.replace("%", "%%")}"'
    return quoted.replace("\\", "\\\\")


def escape_desktop_string(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r")


def render_desktop_entry(target: Path, icon: Path | None) -> str:
    lines = [
        "[Desktop Entry]",
        "Type=Application",
        "Version=1.5",
        "Name=ATROX",
        "GenericName=CyberSec Workbench",
        "Comment=Central local de operações de Cybersecurity",
        f"Exec={quote_desktop_exec_argument(str(target))}",
        f"TryExec={escape_desktop_string(str(target))}",
        "Terminal=false",
        "Categories=System;Security;",
        "StartupNotify=true",
    ]
    if icon is not None:
        lines.append(f"Icon={escape_desktop_string(str(icon))}")
    return "\n".join(lines) + "\n"


def render_windows_launcher(target: Path) -> str:
    escaped_target = str(target).replace("%", "%%")
    return f'@echo off\r\nstart "" "{escaped_target}" %*\r\n'


class ShortcutInstaller:
    def __init__(self, os_family: OsFamily, environ: Mapping[str, str], home: Path) -> None:
        self._os_family = os_family
        self._environ = environ
        self._home = home

    def location(self) -> Path | None:
        if self._os_family is OsFamily.LINUX:
            data_home = self._environ.get("XDG_DATA_HOME", "").strip()
            base = Path(data_home) if data_home else self._home / ".local" / "share"
            return base / "applications" / DESKTOP_ENTRY_NAME
        if self._os_family is OsFamily.WINDOWS:
            app_data = self._environ.get("APPDATA", "").strip()
            if not app_data:
                return None
            programs = Path(app_data) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
            return programs / WINDOWS_MENU_FOLDER / WINDOWS_LAUNCHER_NAME
        return None

    def install(self, target: Path, icon: Path | None) -> Path:
        location = self.location()
        if location is None:
            raise OSError("Atalho não suportado nesta plataforma")
        location.parent.mkdir(parents=True, exist_ok=True)
        if self._os_family is OsFamily.WINDOWS:
            location.write_bytes(render_windows_launcher(target).encode("utf-8"))
        else:
            location.write_text(render_desktop_entry(target, icon), encoding="utf-8", newline="\n")
            location.chmod(SHORTCUT_FILE_MODE)
        return location

    def managed_paths(self, recorded: str) -> tuple[Path, ...]:
        candidates = [Path(recorded)] if recorded else []
        default = self.location()
        if default is not None:
            candidates.append(default)
        unique = dict.fromkeys(candidates)
        return tuple(path for path in unique if path.is_file())

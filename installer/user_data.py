from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from installer.layout import ProjectLayout
from installer.models import OsFamily
from installer.process import CommandRunner

APPLICATION_ID = "atrox"
PORTABLE_HOME_VARIABLE = "ATROX_HOME"
PATH_QUERY = (
    "from atrox.infrastructure.platform.paths import resolve_app_paths\n"
    "paths = resolve_app_paths()\n"
    "print(paths.config_dir)\n"
    "print(paths.data_dir)\n"
)


@dataclass(frozen=True, slots=True)
class UserDataLocations:
    config_dir: Path
    data_dir: Path
    portable: bool

    @property
    def existing(self) -> tuple[Path, ...]:
        unique = dict.fromkeys((self.config_dir, self.data_dir))
        return tuple(path for path in unique if path.exists())


def default_locations(os_family: OsFamily, environ: Mapping[str, str], home: Path) -> UserDataLocations:
    portable_home = environ.get(PORTABLE_HOME_VARIABLE, "").strip()
    if portable_home:
        base = Path(portable_home)
        return UserDataLocations(config_dir=base / "config", data_dir=base / "data", portable=True)
    if os_family is OsFamily.WINDOWS:
        roaming = Path(environ.get("APPDATA") or home / "AppData" / "Roaming")
        local = Path(environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
        return UserDataLocations(config_dir=roaming / APPLICATION_ID, data_dir=local / APPLICATION_ID, portable=False)
    config_home = Path(environ.get("XDG_CONFIG_HOME") or home / ".config")
    data_home = Path(environ.get("XDG_DATA_HOME") or home / ".local" / "share")
    return UserDataLocations(
        config_dir=config_home / APPLICATION_ID,
        data_dir=data_home / APPLICATION_ID,
        portable=False,
    )


class UserDataLocator:
    def __init__(
        self,
        layout: ProjectLayout,
        runner: CommandRunner,
        environ: Mapping[str, str],
        home: Path,
    ) -> None:
        self._layout = layout
        self._runner = runner
        self._environ = environ
        self._home = home

    def locate(self) -> UserDataLocations:
        fallback = default_locations(self._layout.os_family, self._environ, self._home)
        reported = self._query_application()
        if reported is None:
            return fallback
        config_dir, data_dir = reported
        return UserDataLocations(config_dir=config_dir, data_dir=data_dir, portable=fallback.portable)

    def _query_application(self) -> tuple[Path, Path] | None:
        if not self._layout.venv_python.is_file():
            return None
        output = self._runner.capture([self._layout.venv_python, "-c", PATH_QUERY], cwd=self._layout.root)
        if output is None:
            return None
        lines = [line.strip() for line in output.splitlines() if line.strip()]
        if len(lines) != 2:
            return None
        return Path(lines[0]), Path(lines[1])

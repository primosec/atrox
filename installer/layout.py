from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from installer.models import InterfaceMode, OsFamily

STATE_DIRECTORY_NAME = ".atrox"
STATE_FILE_NAME = "install.toml"
VIRTUAL_ENVIRONMENT_NAME = ".venv"


@dataclass(frozen=True, slots=True)
class ProjectLayout:
    root: Path
    os_family: OsFamily

    @classmethod
    def locate(cls, os_family: OsFamily) -> ProjectLayout:
        return cls(root=Path(__file__).resolve().parent.parent, os_family=os_family)

    @property
    def state_dir(self) -> Path:
        return self.root / STATE_DIRECTORY_NAME

    @property
    def state_file(self) -> Path:
        return self.state_dir / STATE_FILE_NAME

    @property
    def venv_dir(self) -> Path:
        return self.root / VIRTUAL_ENVIRONMENT_NAME

    @property
    def build_dir(self) -> Path:
        return self.root / "build"

    @property
    def dist_dir(self) -> Path:
        return self.root / "dist"

    @property
    def pyproject_file(self) -> Path:
        return self.root / "pyproject.toml"

    @property
    def build_script(self) -> Path:
        return self.root / "packaging" / "build.py"

    @property
    def gui_icon(self) -> Path:
        return self.root / "src" / "atrox" / "presentation" / "gui" / "resources" / "icons" / "atrox.svg"

    @property
    def venv_bin_dir(self) -> Path:
        return self.venv_dir / ("Scripts" if self.os_family is OsFamily.WINDOWS else "bin")

    @property
    def venv_python(self) -> Path:
        return self.venv_bin_dir / f"python{self.os_family.executable_suffix}"

    @property
    def installation_artifacts(self) -> tuple[Path, ...]:
        return (self.venv_dir, self.build_dir, self.dist_dir, self.state_dir)

    def venv_entry_point(self, mode: InterfaceMode) -> Path:
        return self.venv_bin_dir / f"{mode.executable_name}{self.os_family.executable_suffix}"

    def binary_path(self, mode: InterfaceMode) -> Path:
        file_name = f"{mode.executable_name}{self.os_family.executable_suffix}"
        if mode is InterfaceMode.GUI:
            return self.dist_dir / mode.executable_name / file_name
        return self.dist_dir / file_name

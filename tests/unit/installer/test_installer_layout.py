from __future__ import annotations

from pathlib import Path

import pytest

from installer.layout import ProjectLayout
from installer.models import InterfaceMode, OsFamily

pytestmark = pytest.mark.unit

ROOT = Path("/opt/atrox")


def test_linux_virtual_environment_paths() -> None:
    layout = ProjectLayout(ROOT, OsFamily.LINUX)

    assert layout.venv_python == ROOT / ".venv" / "bin" / "python"
    assert layout.venv_entry_point(InterfaceMode.GUI) == ROOT / ".venv" / "bin" / "atrox-gui"
    assert layout.venv_entry_point(InterfaceMode.CLI) == ROOT / ".venv" / "bin" / "atrox"


def test_windows_virtual_environment_paths() -> None:
    layout = ProjectLayout(ROOT, OsFamily.WINDOWS)

    assert layout.venv_python == ROOT / ".venv" / "Scripts" / "python.exe"
    assert layout.venv_entry_point(InterfaceMode.CLI) == ROOT / ".venv" / "Scripts" / "atrox.exe"


@pytest.mark.parametrize(
    ("os_family", "mode", "expected"),
    [
        (OsFamily.LINUX, InterfaceMode.GUI, ROOT / "dist" / "atrox-gui" / "atrox-gui"),
        (OsFamily.LINUX, InterfaceMode.CLI, ROOT / "dist" / "atrox"),
        (OsFamily.WINDOWS, InterfaceMode.GUI, ROOT / "dist" / "atrox-gui" / "atrox-gui.exe"),
        (OsFamily.WINDOWS, InterfaceMode.CLI, ROOT / "dist" / "atrox.exe"),
    ],
)
def test_binary_paths(os_family: OsFamily, mode: InterfaceMode, expected: Path) -> None:
    assert ProjectLayout(ROOT, os_family).binary_path(mode) == expected


def test_state_and_artifacts_stay_inside_project_root() -> None:
    layout = ProjectLayout(ROOT, OsFamily.LINUX)

    assert layout.state_file == ROOT / ".atrox" / "install.toml"
    assert all(path.parent == ROOT for path in layout.installation_artifacts)


def test_locate_points_to_repository_root() -> None:
    layout = ProjectLayout.locate(OsFamily.LINUX)

    assert (layout.root / "installer" / "__main__.py").is_file()
    assert layout.pyproject_file.is_file()

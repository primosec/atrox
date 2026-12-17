from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = pytest.mark.unit

BUILD_SCRIPT = Path(__file__).resolve().parents[3] / "packaging" / "build.py"


@pytest.fixture(scope="module")
def build_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("atrox_packaging_build", BUILD_SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _pairs(arguments: list[str], flag: str) -> list[str]:
    return [arguments[index + 1] for index, value in enumerate(arguments) if value == flag]


def test_cli_target_is_console_onefile_without_qt(build_module: ModuleType) -> None:
    arguments = build_module.pyinstaller_arguments(build_module.TARGETS["cli"], "linux", None)

    assert "--onefile" in arguments
    assert "--console" in arguments
    assert "PySide6" in _pairs(arguments, "--exclude-module")
    assert "atrox.presentation.gui" not in _pairs(arguments, "--collect-submodules")
    assert arguments[-1].endswith("atrox_cli.py")


def test_gui_target_is_windowed_onedir(build_module: ModuleType) -> None:
    arguments = build_module.pyinstaller_arguments(build_module.TARGETS["gui"], "linux", None)

    assert "--onedir" in arguments
    assert "--windowed" in arguments
    assert "atrox.presentation.gui" in _pairs(arguments, "--collect-submodules")
    assert _pairs(arguments, "--name") == ["atrox-gui"]


def test_native_dependencies_are_bundled(build_module: ModuleType) -> None:
    arguments = build_module.pyinstaller_arguments(build_module.TARGETS["cli"], "linux", None)

    assert "sqlcipher3" in _pairs(arguments, "--collect-binaries")
    assert {"argon2", "_cffi_backend"} <= set(_pairs(arguments, "--hidden-import"))
    assert {"--clean", "--noconfirm", "--noupx"} <= set(arguments)


def test_icon_is_only_used_on_windows(build_module: ModuleType, tmp_path: Path) -> None:
    icon = tmp_path / "atrox.ico"
    icon.write_bytes(b"\x00")

    assert build_module.icon_for("linux", tmp_path) is None
    assert build_module.icon_for("win32", tmp_path) == icon
    assert build_module.icon_for("win32", tmp_path / "ausente") is None
    windows_arguments = build_module.pyinstaller_arguments(build_module.TARGETS["gui"], "win32", icon)
    assert _pairs(windows_arguments, "--icon") == [str(icon)]


@pytest.mark.parametrize(
    ("target", "platform_name", "suffix"),
    [
        ("cli", "linux", Path("dist") / "atrox"),
        ("cli", "win32", Path("dist") / "atrox.exe"),
        ("gui", "linux", Path("dist") / "atrox-gui" / "atrox-gui"),
        ("gui", "win32", Path("dist") / "atrox-gui" / "atrox-gui.exe"),
    ],
)
def test_artifact_paths_match_installer_layout(
    build_module: ModuleType,
    target: str,
    platform_name: str,
    suffix: Path,
) -> None:
    artifact = build_module.artifact_path(build_module.TARGETS[target], platform_name)

    assert artifact == build_module.PROJECT_ROOT / suffix

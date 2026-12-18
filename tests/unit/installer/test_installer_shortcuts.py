from __future__ import annotations

from pathlib import Path

import pytest

from installer.models import OsFamily
from installer.shortcuts import (
    ShortcutInstaller,
    quote_desktop_exec_argument,
    render_desktop_entry,
    render_windows_launcher,
)

pytestmark = pytest.mark.unit


def test_desktop_entry_contains_required_keys() -> None:
    entry = render_desktop_entry(Path("/opt/atrox/dist/atrox-gui/atrox-gui"), Path("/opt/atrox/atrox.png"))
    lines = entry.splitlines()
    section = dict(line.split("=", 1) for line in lines[1:])

    assert lines[0] == "[Desktop Entry]"
    assert section["Type"] == "Application"
    assert section["Name"] == "ATROX"
    assert section["Exec"] == '"/opt/atrox/dist/atrox-gui/atrox-gui"'
    assert section["Icon"] == "/opt/atrox/atrox.png"
    assert section["Terminal"] == "false"


def test_desktop_entry_without_icon_omits_key() -> None:
    assert "Icon=" not in render_desktop_entry(Path("/opt/atrox/atrox-gui"), None)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("/opt/my apps/atrox", '"/opt/my apps/atrox"'),
        ('/opt/a"b', '"/opt/a\\\\"b"'),
        ("/opt/$HOME", '"/opt/\\\\$HOME"'),
        ("/opt/100%", '"/opt/100%%"'),
    ],
)
def test_exec_argument_quoting(value: str, expected: str) -> None:
    assert quote_desktop_exec_argument(value) == expected


def test_windows_launcher_uses_crlf_and_escapes_percent() -> None:
    launcher = render_windows_launcher(Path("C:/Apps/100%/atrox-gui.exe"))

    assert launcher.startswith("@echo off\r\n")
    assert "100%%" in launcher
    assert launcher.endswith("%*\r\n")


def test_linux_location_respects_xdg_data_home(tmp_path: Path) -> None:
    installer = ShortcutInstaller(OsFamily.LINUX, {"XDG_DATA_HOME": str(tmp_path)}, Path("/home/analista"))

    assert installer.location() == tmp_path / "applications" / "atrox.desktop"


def test_linux_location_defaults_to_local_share() -> None:
    installer = ShortcutInstaller(OsFamily.LINUX, {}, Path("/home/analista"))

    assert installer.location() == Path("/home/analista/.local/share/applications/atrox.desktop")


def test_windows_location_requires_appdata() -> None:
    assert ShortcutInstaller(OsFamily.WINDOWS, {}, Path("C:/Users/a")).location() is None


def test_windows_location_uses_start_menu() -> None:
    location = ShortcutInstaller(OsFamily.WINDOWS, {"APPDATA": "C:/Users/a/AppData/Roaming"}, Path("C:/Users/a"))

    assert location.location() == Path(
        "C:/Users/a/AppData/Roaming/Microsoft/Windows/Start Menu/Programs/ATROX/ATROX.cmd"
    )


def test_install_writes_desktop_entry(tmp_path: Path) -> None:
    installer = ShortcutInstaller(OsFamily.LINUX, {"XDG_DATA_HOME": str(tmp_path)}, tmp_path)

    created = installer.install(tmp_path / "atrox-gui", None)

    assert created.read_text(encoding="utf-8").startswith("[Desktop Entry]\n")
    assert installer.managed_paths("") == (created,)


def test_other_platforms_have_no_shortcut_location() -> None:
    assert ShortcutInstaller(OsFamily.OTHER, {}, Path("/home/a")).location() is None

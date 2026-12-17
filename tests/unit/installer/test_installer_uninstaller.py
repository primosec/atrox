from __future__ import annotations

from pathlib import Path

import pytest

from installer.models import OsFamily
from installer.uninstaller import is_safe_to_delete, remove_path
from installer.user_data import default_locations

pytestmark = pytest.mark.unit

HOME = Path("/home/analista")


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        (HOME / ".local" / "share" / "atrox", True),
        (HOME / ".config" / "atrox", True),
        (HOME, False),
        (Path("/home"), False),
        (Path("/"), False),
        (Path("/opt"), False),
    ],
)
def test_is_safe_to_delete(path: Path, expected: bool) -> None:
    assert is_safe_to_delete(path, HOME) is expected


def test_linux_default_locations_follow_xdg() -> None:
    locations = default_locations(OsFamily.LINUX, {}, HOME)

    assert locations.config_dir == HOME / ".config" / "atrox"
    assert locations.data_dir == HOME / ".local" / "share" / "atrox"
    assert not locations.portable


def test_xdg_overrides_are_respected() -> None:
    locations = default_locations(OsFamily.LINUX, {"XDG_DATA_HOME": "/srv/data"}, HOME)

    assert locations.data_dir == Path("/srv/data/atrox")


def test_portable_home_takes_precedence() -> None:
    locations = default_locations(OsFamily.WINDOWS, {"ATROX_HOME": "/media/usb/atrox"}, HOME)

    assert locations.config_dir == Path("/media/usb/atrox/config")
    assert locations.data_dir == Path("/media/usb/atrox/data")
    assert locations.portable


def test_windows_default_locations() -> None:
    environ = {"APPDATA": "/w/Roaming", "LOCALAPPDATA": "/w/Local"}

    locations = default_locations(OsFamily.WINDOWS, environ, HOME)

    assert locations.config_dir == Path("/w/Roaming/atrox")
    assert locations.data_dir == Path("/w/Local/atrox")


def test_existing_lists_only_present_directories(tmp_path: Path) -> None:
    environ = {"XDG_CONFIG_HOME": str(tmp_path / "config"), "XDG_DATA_HOME": str(tmp_path / "data")}
    (tmp_path / "data" / "atrox").mkdir(parents=True)

    locations = default_locations(OsFamily.LINUX, environ, tmp_path)

    assert locations.existing == (tmp_path / "data" / "atrox",)


def test_remove_path_handles_directories_files_and_symlinks(tmp_path: Path) -> None:
    directory = tmp_path / "dir"
    (directory / "nested").mkdir(parents=True)
    (directory / "nested" / "file.txt").write_text("x", encoding="utf-8")
    target = tmp_path / "keep"
    target.mkdir()
    link = tmp_path / "link"
    link.symlink_to(target, target_is_directory=True)

    remove_path(directory)
    remove_path(link)

    assert not directory.exists()
    assert not link.exists()
    assert target.is_dir()

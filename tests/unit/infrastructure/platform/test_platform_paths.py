from __future__ import annotations

from pathlib import Path

import pytest

from atrox.infrastructure.platform.paths import (
    HOME_ENVIRONMENT_VARIABLE,
    ensure_private_directories,
    resolve_app_paths,
)

pytestmark = pytest.mark.unit


def test_atrox_home_switches_to_portable_layout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(HOME_ENVIRONMENT_VARIABLE, str(tmp_path))

    paths = resolve_app_paths()

    assert paths.config_dir == tmp_path.resolve() / "config"
    assert paths.data_dir == tmp_path.resolve() / "data"
    assert paths.database_file == tmp_path.resolve() / "data" / "atrox.db"


def test_relative_atrox_home_is_made_absolute(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)

    paths = resolve_app_paths({HOME_ENVIRONMENT_VARIABLE: "portable"})

    assert paths.data_dir == tmp_path.resolve() / "portable" / "data"
    assert paths.data_dir.is_absolute()


def test_blank_atrox_home_falls_back_to_user_directories(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(HOME_ENVIRONMENT_VARIABLE, "   ")

    paths = resolve_app_paths()

    assert paths.config_dir.name == "atrox"
    assert paths.data_dir.name == "atrox"
    assert paths.config_dir.is_absolute()


def test_user_directories_without_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(HOME_ENVIRONMENT_VARIABLE, raising=False)

    paths = resolve_app_paths()

    assert paths.config_dir.name == "atrox"
    assert paths.data_dir.name == "atrox"


def test_ensure_private_directories_creates_every_directory(tmp_path: Path) -> None:
    paths = resolve_app_paths({HOME_ENVIRONMENT_VARIABLE: str(tmp_path / "home")})

    ensure_private_directories(paths)
    ensure_private_directories(paths)

    assert all(directory.is_dir() for directory in paths.private_directories)

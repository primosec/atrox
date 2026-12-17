from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

import platformdirs

from atrox.application.common.paths import AppPaths
from atrox.infrastructure.platform.files import ensure_private_directory

APPLICATION_NAME = "atrox"
HOME_ENVIRONMENT_VARIABLE = "ATROX_HOME"
PORTABLE_CONFIG_DIRECTORY = "config"
PORTABLE_DATA_DIRECTORY = "data"


def resolve_app_paths(environment: Mapping[str, str] | None = None) -> AppPaths:
    variables = os.environ if environment is None else environment
    home = variables.get(HOME_ENVIRONMENT_VARIABLE, "").strip()
    if home:
        return _portable_paths(Path(home))
    return _user_paths()


def ensure_private_directories(paths: AppPaths) -> None:
    for directory in paths.private_directories:
        ensure_private_directory(directory)


def _portable_paths(home: Path) -> AppPaths:
    base = home.expanduser().resolve()
    return AppPaths(config_dir=base / PORTABLE_CONFIG_DIRECTORY, data_dir=base / PORTABLE_DATA_DIRECTORY)


def _user_paths() -> AppPaths:
    return AppPaths(
        config_dir=Path(platformdirs.user_config_dir(APPLICATION_NAME, appauthor=False, roaming=True)),
        data_dir=Path(platformdirs.user_data_dir(APPLICATION_NAME, appauthor=False)),
    )

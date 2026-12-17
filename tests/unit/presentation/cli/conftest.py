from __future__ import annotations

from pathlib import Path

import pytest

from atrox.application.common import AppPaths
from tests.fakes import STRONG_PASSWORD, build_fake_infrastructure, build_service_graph
from tests.unit.presentation.cli.cli_support import TERMINAL_COLUMNS, CliHarness


@pytest.fixture(autouse=True)
def isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("ATROX_HOME", str(tmp_path))
    monkeypatch.setenv("COLUMNS", TERMINAL_COLUMNS)
    return tmp_path


@pytest.fixture
def cli_paths(isolated_home: Path) -> AppPaths:
    return AppPaths(config_dir=isolated_home / "config", data_dir=isolated_home / "data")


@pytest.fixture
def harness(cli_paths: AppPaths) -> CliHarness:
    return CliHarness(build_service_graph(build_fake_infrastructure(cli_paths)))


@pytest.fixture
def authenticated_harness(harness: CliHarness) -> CliHarness:
    harness.initialize(keep_session=True)
    return harness


@pytest.fixture
def password_line() -> str:
    return f"{STRONG_PASSWORD}\n"

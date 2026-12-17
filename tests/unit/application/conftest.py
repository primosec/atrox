from __future__ import annotations

from pathlib import Path

import pytest

from atrox.application.common import AppPaths
from tests.fakes import (
    STRONG_PASSWORD,
    FakeInfrastructure,
    FixedClock,
    ServiceGraph,
    build_fake_infrastructure,
    build_service_graph,
)


@pytest.fixture
def app_paths(tmp_path: Path) -> AppPaths:
    paths = AppPaths(config_dir=tmp_path / "config", data_dir=tmp_path / "data")
    for directory in paths.private_directories:
        directory.mkdir(parents=True, exist_ok=True)
    return paths


@pytest.fixture
def infra(app_paths: AppPaths, clock: FixedClock) -> FakeInfrastructure:
    return build_fake_infrastructure(app_paths, clock=clock)


@pytest.fixture
def services(infra: FakeInfrastructure) -> ServiceGraph:
    return build_service_graph(infra)


@pytest.fixture
def app(services: ServiceGraph) -> ServiceGraph:
    services.auth.initialize(STRONG_PASSWORD, STRONG_PASSWORD)
    return services


@pytest.fixture
def tools_root(tmp_path: Path) -> Path:
    root = (tmp_path / "tools").resolve()
    root.mkdir()
    return root

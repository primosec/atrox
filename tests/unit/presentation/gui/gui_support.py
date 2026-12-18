from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QCoreApplication

from atrox.application.common import AppPaths
from atrox.bootstrap.container import Container
from atrox.presentation.gui.context import GuiContext
from atrox.presentation.gui.feedback import ErrorPresenter
from atrox.presentation.gui.navigation import AppEvents
from atrox.presentation.gui.workers import TaskRunner
from tests.fakes import STRONG_PASSWORD, ServiceGraph, build_fake_infrastructure, build_service_graph

SETTLE_ROUNDS = 6
WAIT_MILLISECONDS = 5_000


@dataclass
class ErrorSink:
    errors: list[BaseException] = field(default_factory=list)

    def __call__(self, error: BaseException) -> None:
        self.errors.append(error)


@dataclass(frozen=True)
class GuiHarness:
    graph: ServiceGraph
    container: Container
    context: GuiContext
    errors: ErrorSink

    def settle(self) -> None:
        for _ in range(SETTLE_ROUNDS):
            self.context.tasks.wait_for_done(WAIT_MILLISECONDS)
            QCoreApplication.processEvents()


def build_paths(root: Path) -> AppPaths:
    paths = AppPaths(config_dir=root / "config", data_dir=root / "data")
    for directory in paths.private_directories:
        directory.mkdir(parents=True, exist_ok=True)
    return paths


def container_from(graph: ServiceGraph) -> Container:
    return Container(
        paths=graph.infra.paths,
        session=graph.session,
        settings_store=graph.infra.settings_store,
        audit=graph.audit,
        auth=graph.auth,
        catalog=graph.catalog,
        tool_overview=graph.tool_overview,
        scaffold=graph.scaffold,
        scanner=graph.scanner,
        executions=graph.executions,
        dashboard=graph.dashboard,
        labs=graph.labs,
        reports=graph.reports,
        backups=graph.backups,
        settings=graph.settings,
    )


def build_harness(root: Path, *, initialized: bool = True) -> GuiHarness:
    graph = build_service_graph(build_fake_infrastructure(build_paths(root)))
    if initialized:
        graph.auth.initialize(STRONG_PASSWORD, STRONG_PASSWORD)
    container = container_from(graph)
    errors = ErrorSink()
    context = GuiContext(container=container, tasks=TaskRunner(errors), events=AppEvents(), errors=ErrorPresenter())
    return GuiHarness(graph=graph, container=container, context=context, errors=errors)

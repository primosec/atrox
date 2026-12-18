from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from typer.testing import CliRunner, Result

from atrox.bootstrap.container import Container
from atrox.domain.entities import Tool
from atrox.domain.value_objects import RiskLevel
from atrox.presentation.cli.app import app, root_command
from atrox.presentation.cli.context import CliState
from atrox.presentation.cli.interactive import InteractiveConsole
from tests.fakes import STRONG_PASSWORD, ServiceGraph, content_hash, make_tool

TERMINAL_COLUMNS = "220"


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


class CliHarness:
    def __init__(self, graph: ServiceGraph) -> None:
        self.graph = graph
        self.container = container_from(graph)
        self.state = CliState(lambda: self.container)
        self.runner = CliRunner()

    def invoke(self, args: Sequence[str], input_text: str | None = None) -> Result:
        return self.runner.invoke(app, list(args), input=input_text, obj=self.state, env={"COLUMNS": TERMINAL_COLUMNS})

    def initialize(self, *, keep_session: bool = False) -> None:
        self.graph.auth.initialize(STRONG_PASSWORD, STRONG_PASSWORD)
        if not keep_session:
            self.graph.auth.logout()


def host_ready_tool(graph: ServiceGraph, root: Path, **overrides: Any) -> Tool:
    profile = graph.profile("host-safe")
    pinned = content_hash(f"reviewed:{root}")
    defaults: dict[str, Any] = {
        "execution_profile_id": profile.id,
        "risk_level": RiskLevel.LOW,
        "content_hash": pinned,
    }
    tool = make_tool(root, **{**defaults, **overrides})
    entrypoint = tool.entrypoint_path
    if entrypoint is not None:
        graph.infra.file_hasher.set(entrypoint, pinned)
    return graph.add_tool(tool)


def run_interactive(harness: CliHarness, input_text: str, clock: Callable[[], float] | None = None) -> tuple[int, str]:
    console = InteractiveConsole(harness.state, root_command(app), clock or time.monotonic)
    with harness.runner.isolation(input=input_text, env={"COLUMNS": TERMINAL_COLUMNS}) as streams:
        exit_code = console.run()
        output = streams[2].getvalue().decode("utf-8")
    return exit_code, output

from __future__ import annotations

from pathlib import Path

import pytest

from atrox.domain.entities import ParameterKind, ToolParameter
from atrox.presentation.cli.formatters.tool_page import run_command
from tests.fakes import make_tool

pytestmark = pytest.mark.unit


def test_run_command_lists_only_required_parameters_without_default(tmp_path: Path) -> None:
    parameters = (
        ToolParameter("file", ParameterKind.FILE, flag="--file", required=True),
        ToolParameter("algorithm", ParameterKind.CHOICE, flag="--algorithm", required=True, choices=("md5", "sha1")),
        ToolParameter("mode", ParameterKind.CHOICE, flag="--mode", choices=("fast", "full"), default="fast"),
        ToolParameter("label", ParameterKind.TEXT),
    )
    tool = make_tool(tmp_path, id=7, parameters=parameters)

    assert run_command(tool) == "atrox run 7 --param file=/caminho/absoluto/arquivo --param algorithm=md5"


def test_run_command_without_parameters_is_plain(tmp_path: Path) -> None:
    assert run_command(make_tool(tmp_path, id=3)) == "atrox run 3"

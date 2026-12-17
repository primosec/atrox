from __future__ import annotations

from pathlib import Path

import pytest

from atrox.domain.value_objects import Language, RiskLevel
from atrox.presentation.gui.presenters.arguments import ArgumentSyntaxError, split_arguments
from atrox.presentation.gui.presenters.formatting import format_bytes, format_countdown, format_duration, parse_tags
from atrox.presentation.gui.presenters.tool_filter import ToolFilter
from atrox.presentation.gui.presenters.tool_rows import ToolRow
from tests.fakes import make_tool

pytestmark = pytest.mark.gui


def _row(tmp_path: Path, **overrides: object) -> ToolRow:
    return ToolRow(tool=make_tool(tmp_path, **overrides), category="Recon", profile="Nenhum")


def test_posix_arguments_are_split_like_a_shell_without_running_one() -> None:
    assert split_arguments('--alvo "10.0.0.5 10.0.0.6" -v; rm', windows=False) == (
        "--alvo",
        "10.0.0.5 10.0.0.6",
        "-v;",
        "rm",
    )


def test_unbalanced_quotes_are_rejected() -> None:
    with pytest.raises(ArgumentSyntaxError):
        split_arguments('--nome "aberto', windows=False)
    with pytest.raises(ArgumentSyntaxError):
        split_arguments('--nome "aberto', windows=True)


def test_windows_splitter_groups_quoted_arguments() -> None:
    assert split_arguments(r'-p "C:\Program Files\x" ""  final', windows=True) == (
        "-p",
        r"C:\Program Files\x",
        "",
        "final",
    )


def test_tool_filter_combines_all_criteria(tmp_path: Path) -> None:
    row = _row(tmp_path, language=Language.PYTHON, risk_level=RiskLevel.HIGH, favorite=True, tags=frozenset({"web"}))

    assert ToolFilter(text="SCANNER", language=Language.PYTHON, risk=RiskLevel.HIGH, tag="web").matches(row)
    assert ToolFilter(favorites_only=True).matches(row)
    assert not ToolFilter(language=Language.GO).matches(row)
    assert not ToolFilter(tag="forense").matches(row)
    assert not ToolFilter(category_ids=frozenset({999})).matches(row)


def test_formatting_helpers() -> None:
    assert format_bytes(512) == "512 B"
    assert format_bytes(1_048_576) == "1.0 MiB"
    assert format_duration(75) == "1min 15s"
    assert format_countdown(65) == "01:05"
    assert parse_tags(" web, recon;; lab ") == ("web", "recon", "lab")

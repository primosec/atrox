from __future__ import annotations

from pathlib import Path

import pytest

from atrox.application.session import SessionState
from atrox.presentation.gui.main_window import MainWindow
from atrox.presentation.gui.navigation import NAVIGATION, PageKey
from atrox.presentation.gui.pages.dashboard import DashboardPage
from atrox.presentation.gui.pages.tools import ToolsPage
from tests.fakes import STRONG_PASSWORD, make_tool
from tests.unit.presentation.gui.gui_support import GuiHarness

pytestmark = pytest.mark.gui


def _session_state(harness: GuiHarness) -> SessionState:
    return harness.container.session.state


def _is_locked(window: MainWindow) -> bool:
    return window.is_locked


def _window(harness: GuiHarness) -> MainWindow:
    window = MainWindow(harness.context)
    harness.settle()
    return window


def test_main_window_builds_every_navigation_page(harness: GuiHarness) -> None:
    window = _window(harness)

    for entry in NAVIGATION:
        window.navigate(entry.key)
        harness.settle()
        assert window.current_page is entry.key

    assert harness.errors.errors == []
    assert window.minimumWidth() >= 1100
    window.close()


def test_dashboard_shows_real_catalog_counts(harness: GuiHarness, tmp_path: Path) -> None:
    harness.graph.add_tool(make_tool(tmp_path, name="recon-dns"))
    window = _window(harness)

    dashboard = window.page(PageKey.DASHBOARD)

    assert isinstance(dashboard, DashboardPage)
    assert dashboard.snapshot is not None
    assert dashboard.snapshot.total_tools == 1
    window.close()


def test_global_search_opens_tools_filtered(harness: GuiHarness, tmp_path: Path) -> None:
    harness.graph.add_tool(make_tool(tmp_path, name="recon-dns"))
    harness.graph.add_tool(make_tool(tmp_path / "outra", name="volatility"))
    window = _window(harness)

    window.top_bar.search_submitted.emit("volat")
    harness.settle()

    tools = window.page(PageKey.TOOLS)
    assert window.current_page is PageKey.TOOLS
    assert isinstance(tools, ToolsPage)
    assert tools.catalog.table.visible_count() == 1
    window.close()


def test_lock_screen_hides_workspace_and_unlocks_with_password(harness: GuiHarness) -> None:
    window = _window(harness)
    window.show()

    window.lock()
    harness.settle()

    assert _is_locked(window)
    assert not window.workspace.isVisible()
    assert _session_state(harness) is SessionState.LOCKED

    window.lock_screen.unlock_requested.emit(STRONG_PASSWORD)
    harness.settle()

    assert not _is_locked(window)
    assert window.workspace.isVisible()
    assert _session_state(harness) is SessionState.ACTIVE
    window.close()


def test_wrong_password_keeps_session_locked(harness: GuiHarness) -> None:
    window = _window(harness)
    window.lock()
    harness.settle()

    window.lock_screen.unlock_requested.emit("senha-incorreta-123")
    harness.settle()

    assert _is_locked(window)
    assert harness.container.session.is_locked
    window.close()

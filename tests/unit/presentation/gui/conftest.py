from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication, QThreadPool
from PySide6.QtWidgets import QApplication

from atrox.presentation.gui.app import create_application
from tests.unit.presentation.gui.gui_support import GuiHarness, build_harness

POOL_DRAIN_MS = 10_000


@pytest.fixture(scope="session", autouse=True)
def qt_application() -> Iterator[QApplication]:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    yield create_application(["atrox-tests"])


@pytest.fixture(autouse=True)
def drained_thread_pool() -> Iterator[None]:
    yield
    QThreadPool.globalInstance().waitForDone(POOL_DRAIN_MS)
    QCoreApplication.processEvents()


@pytest.fixture
def harness(tmp_path: Path) -> GuiHarness:
    return build_harness(tmp_path)


@pytest.fixture
def fresh_harness(tmp_path: Path) -> GuiHarness:
    return build_harness(tmp_path, initialized=False)

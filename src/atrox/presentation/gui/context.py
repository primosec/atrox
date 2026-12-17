from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from atrox.presentation.gui.feedback import ErrorPresenter
from atrox.presentation.gui.navigation import AppEvents
from atrox.presentation.gui.workers import TaskRunner

if TYPE_CHECKING:
    from atrox.bootstrap.container import Container


@dataclass(frozen=True, slots=True)
class GuiContext:
    container: Container
    tasks: TaskRunner
    events: AppEvents
    errors: ErrorPresenter

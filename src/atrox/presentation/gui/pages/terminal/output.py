from __future__ import annotations

from dataclasses import dataclass

from atrox.domain.value_objects import OutputStream
from atrox.presentation.gui.workers import ProgressReporter


@dataclass(frozen=True, slots=True)
class OutputChunk:
    stream: OutputStream
    text: str


class ReportingSink:
    def __init__(self, report: ProgressReporter) -> None:
        self._report = report

    def __call__(self, stream: OutputStream, chunk: str) -> None:
        self._report(OutputChunk(stream, chunk))

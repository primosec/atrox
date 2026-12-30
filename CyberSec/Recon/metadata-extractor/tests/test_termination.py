from __future__ import annotations

import io
import json
import signal
from pathlib import Path
from typing import Any

import pytest

from metadata_extractor import TOOL_VERSION
from metadata_extractor.cli import app
from metadata_extractor.reports.json_report import render_json


def test_termination_while_writing_does_not_lose_the_result(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    source = tmp_path / "entrada.txt"
    source.write_text("https://example.com/", encoding="utf-8")
    received: list[int] = []
    out = io.StringIO()

    def interrupted_render(*args: Any, **options: Any) -> str:
        signal.raise_signal(signal.SIGTERM)
        return render_json(*args, **options)

    monkeypatch.setattr(app, "render_json", interrupted_render)
    previous = signal.signal(signal.SIGTERM, lambda number, _frame: received.append(number))
    try:
        app.run([f"--file={source}", "--format=json"], stdout=out, stderr=io.StringIO())
    finally:
        signal.signal(signal.SIGTERM, previous)

    assert received == []
    assert json.loads(out.getvalue())["tool"]["version"] == TOOL_VERSION

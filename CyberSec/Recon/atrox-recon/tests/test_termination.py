from __future__ import annotations

import io
import json
import signal
from pathlib import Path
from typing import Any

import pytest

from atrox_recon import TOOL_VERSION
from atrox_recon.cli import app
from atrox_recon.reports.json_report import render_json
from tests.test_main import Factory


def test_termination_while_writing_does_not_lose_the_result(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    received: list[int] = []
    out = io.StringIO()

    def interrupted_render(*args: Any, **options: Any) -> str:
        signal.raise_signal(signal.SIGTERM)
        return render_json(*args, **options)

    monkeypatch.setattr(app, "render_json", interrupted_render)
    previous = signal.signal(signal.SIGTERM, lambda number, _frame: received.append(number))
    try:
        app.run(
            ["example.com", "--format=json"],
            stdout=out,
            stderr=io.StringIO(),
            service_factory=Factory(),
            environment={},
            home=tmp_path,
        )
    finally:
        signal.signal(signal.SIGTERM, previous)

    assert received == []
    assert TOOL_VERSION in json.dumps(json.loads(out.getvalue()))

from __future__ import annotations

import io
import json
import signal
from typing import Any

import pytest

from asn_explorer import TOOL_VERSION
from asn_explorer.cli import app
from asn_explorer.reports.json_report import render_json
from tests.fakes import build_service


def test_termination_while_writing_does_not_lose_the_result(monkeypatch: pytest.MonkeyPatch) -> None:
    received: list[int] = []
    out = io.StringIO()

    def interrupted_render(*args: Any, **options: Any) -> str:
        signal.raise_signal(signal.SIGTERM)
        return render_json(*args, **options)

    monkeypatch.setattr(app, "render_json", interrupted_render)
    previous = signal.signal(signal.SIGTERM, lambda number, _frame: received.append(number))
    try:
        app.run(["AS13335", "--format=json"], stdout=out, stderr=io.StringIO(), service_factory=build_service)
    finally:
        signal.signal(signal.SIGTERM, previous)

    assert received == []
    assert json.loads(out.getvalue())["tool"]["version"] == TOOL_VERSION

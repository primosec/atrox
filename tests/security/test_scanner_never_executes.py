from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from atrox.domain.entities import MANIFEST_FILE_NAME, ScanOptions, ToolDiscovered
from atrox.infrastructure.filesystem.hasher import Sha256FileHasher
from atrox.infrastructure.filesystem.scanner import FilesystemScanner

pytestmark = pytest.mark.security


class CancelToken:
    cancelled = False


def _trap(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if os.name == "posix":
        path.chmod(0o755)
    return path


def _plant_traps(root: Path, markers: Path) -> list[Path]:
    shell_marker = markers / "shell"
    python_marker = markers / "python"
    shebang_marker = markers / "shebang"
    setup_marker = markers / "setup"
    project_marker = markers / "project"
    return [
        _trap(root / "recon" / "trap.sh", f'#!/bin/sh\ntouch "{shell_marker}"\n'),
        _trap(
            root / "recon" / "trap.py",
            f"#!/usr/bin/env python3\nimport pathlib\npathlib.Path({str(python_marker)!r}).touch()\n",
        ),
        _trap(
            root / "pentest" / "trap",
            f"#!/usr/bin/env python3\nimport pathlib\npathlib.Path({str(shebang_marker)!r}).touch()\n",
        ),
        _trap(
            root / "projects" / "kit" / "setup.py",
            f"import pathlib\npathlib.Path({str(setup_marker)!r}).touch()\n",
        ),
        _trap(
            root / "projects" / "kit" / "main.py",
            f"import pathlib\npathlib.Path({str(project_marker)!r}).touch()\n",
        ),
        _trap(
            root / "projects" / "declared" / MANIFEST_FILE_NAME,
            '[tool]\nname = "declared"\nentrypoint = "run.sh"\n[execution]\nprofile = "host-safe"\n',
        ),
        _trap(root / "projects" / "declared" / "run.sh", f'#!/bin/sh\ntouch "{project_marker}"\n'),
    ]


def _fingerprint(paths: list[Path]) -> dict[Path, tuple[str, int, int]]:
    return {
        path: (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns, path.stat().st_mode)
        for path in paths
    }


def test_scanner_never_executes_or_modifies_discovered_files(tmp_path: Path) -> None:
    root = tmp_path / "arsenal"
    markers = tmp_path / "markers"
    markers.mkdir()
    traps = _plant_traps(root, markers)
    before = _fingerprint(traps)

    events = list(FilesystemScanner(Sha256FileHasher()).scan(root, ScanOptions(), CancelToken()))

    assert sum(isinstance(event, ToolDiscovered) for event in events) == 5
    assert list(markers.iterdir()) == []
    assert _fingerprint(traps) == before
    assert sorted(path.name for path in root.rglob("*")) == sorted(
        {path.name for path in traps} | {"recon", "pentest", "projects", "kit", "declared"}
    )


def test_manifest_profile_is_metadata_only(tmp_path: Path) -> None:
    root = tmp_path / "arsenal"
    project = root / "tool"
    _trap(project / MANIFEST_FILE_NAME, '[tool]\nentrypoint = "main.py"\n[execution]\nprofile = "host-safe"\n')
    _trap(project / "main.py", "print(1)\n")

    events = list(FilesystemScanner(Sha256FileHasher()).scan(root, ScanOptions(), CancelToken()))
    tools = [event.tool for event in events if isinstance(event, ToolDiscovered)]

    assert len(tools) == 1
    assert tools[0].manifest is not None
    assert tools[0].manifest.profile == "host-safe"

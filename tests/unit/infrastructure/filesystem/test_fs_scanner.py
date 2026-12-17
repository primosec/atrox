from __future__ import annotations

import hashlib
import os
from pathlib import Path, PurePath, PurePosixPath

import pytest

from atrox.domain.entities import (
    MANIFEST_FILE_NAME,
    DiscoveredTool,
    PathSkipped,
    ScanEvent,
    ScanFailed,
    ScanOptions,
    ScanProgress,
    SkipReason,
    ToolDiscovered,
)
from atrox.domain.errors import DomainValidationError
from atrox.domain.value_objects import Language
from atrox.infrastructure.filesystem.hasher import Sha256FileHasher
from atrox.infrastructure.filesystem.scanner import FilesystemScanner

pytestmark = pytest.mark.unit

POSIX_ONLY = pytest.mark.skipif(os.name != "posix", reason="requer recursos POSIX")


class CancelToken:
    def __init__(self) -> None:
        self.cancelled = False


def _scanner() -> FilesystemScanner:
    return FilesystemScanner(Sha256FileHasher())


def _scan(root: Path, options: ScanOptions | None = None) -> list[ScanEvent]:
    return list(_scanner().scan(root, options or ScanOptions(), CancelToken()))


def _tools(events: list[ScanEvent]) -> dict[str, DiscoveredTool]:
    return {str(event.tool.source_path): event.tool for event in events if isinstance(event, ToolDiscovered)}


def _skipped(events: list[ScanEvent], reason: SkipReason) -> list[Path]:
    return [event.path for event in events if isinstance(event, PathSkipped) and event.reason is reason]


def _write(path: Path, content: str | bytes = "print('ok')\n") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8")
    return path


@pytest.fixture
def root(tmp_path: Path) -> Path:
    directory = tmp_path / "Arsenal"
    directory.mkdir()
    return directory.resolve()


def test_empty_directory_emits_only_final_progress(root: Path) -> None:
    events = _scan(root)

    assert events == [ScanProgress(directories_visited=1, files_seen=0)]


def test_standalone_scripts_become_tools_with_category_hints(root: Path) -> None:
    top = _write(root / "top.py")
    recon = _write(root / "Recon" / "scan.sh", "#!/bin/sh\necho hi\n")
    web = _write(root / "pentest" / "web" / "fuzz.js", "console.log(1)\n")

    tools = _tools(_scan(root))

    assert set(tools) == {str(top), str(recon), str(web)}
    assert tools[str(top)].category_hint == "arsenal"
    assert tools[str(recon)].category_hint == "recon"
    assert tools[str(web)].category_hint == "pentest"
    assert tools[str(recon)].language is Language.SHELL
    assert tools[str(web)].language is Language.JAVASCRIPT


def test_standalone_tool_metadata(root: Path) -> None:
    script = _write(root / "recon" / "probe.py", "print('probe')\n")

    tool = _tools(_scan(root))[str(script)]

    assert tool.root_path == script.parent
    assert tool.name == "probe.py"
    assert tool.entrypoint == PurePath("probe.py")
    assert tool.content_hash is not None
    assert tool.content_hash.hexdigest == hashlib.sha256(b"print('probe')\n").hexdigest()
    assert tool.size_bytes == len(b"print('probe')\n")
    assert tool.files_count == 1
    assert tool.is_binary is False


def test_documentation_and_configuration_are_not_tools(root: Path) -> None:
    _write(root / "README.md", "# docs\n")
    _write(root / "notes.txt", "notes\n")
    _write(root / "config.json", "{}\n")
    _write(root / "settings.yaml", "a: 1\n")
    _write(root / "random.dat", "data\n")

    assert _tools(_scan(root)) == {}


def test_hidden_files_are_skipped(root: Path) -> None:
    _write(root / ".hidden.py")
    _write(root / ".secret" / "tool.py")

    assert _tools(_scan(root)) == {}


def test_extensionless_script_detected_by_shebang(root: Path) -> None:
    script = _write(root / "tools" / "enum", "#!/usr/bin/env python3\nprint(1)\n")

    tool = _tools(_scan(root))[str(script)]

    assert tool.language is Language.PYTHON


def test_binaries_are_flagged(root: Path) -> None:
    elf = _write(root / "bin" / "implant", b"\x7fELF" + b"\x00" * 32)
    exe = _write(root / "bin" / "agent.exe", b"MZ" + b"\x00" * 32)

    tools = _tools(_scan(root))

    assert tools[str(elf)].is_binary is True
    assert tools[str(elf)].language is Language.BINARY
    assert tools[str(exe)].is_binary is True


def test_project_with_manifest_is_single_tool(root: Path) -> None:
    project = root / "recon" / "subfinder"
    _write(
        project / MANIFEST_FILE_NAME,
        '[tool]\nname = "Sub Finder"\nentrypoint = "app/run.py"\ntags = ["dns"]\n',
    )
    entry = _write(project / "app" / "run.py", "print('run')\n")
    _write(project / "app" / "helpers.py")
    _write(project / "lib" / "extra.sh", "echo\n")

    tools = _tools(_scan(root))

    assert set(tools) == {str(project)}
    tool = tools[str(project)]
    assert tool.root_path == project
    assert tool.name == "subfinder"
    assert tool.entrypoint == PurePosixPath("app/run.py")
    assert tool.language is Language.PYTHON
    assert tool.category_hint == "recon"
    assert tool.manifest is not None
    assert tool.manifest.name == "Sub Finder"
    assert tool.content_hash is not None
    assert tool.content_hash.hexdigest == hashlib.sha256(entry.read_bytes()).hexdigest()
    assert tool.files_count == 4


def test_invalid_manifest_is_reported_and_project_still_cataloged(root: Path) -> None:
    project = root / "broken"
    manifest = _write(project / MANIFEST_FILE_NAME, "[tool\nname=")
    _write(project / "main.py")

    events = _scan(root)
    tools = _tools(events)

    assert _skipped(events, SkipReason.INVALID_MANIFEST) == [manifest]
    assert tools[str(project)].manifest is None
    assert tools[str(project)].entrypoint == PurePosixPath("main.py")


def test_project_without_manifest_uses_heuristic_entrypoint(root: Path) -> None:
    project = root / "exploitation" / "kit"
    _write(project / "requirements.txt", "requests\n")
    _write(project / "run.py", "print('x')\n")
    _write(project / "main.py", "print('main')\n")

    tool = _tools(_scan(root))[str(project)]

    assert tool.entrypoint == PurePosixPath("main.py")
    assert tool.category_hint == "exploitation"


def test_project_without_entrypoint_uses_dominant_language(root: Path) -> None:
    project = root / "gokit"
    _write(project / "go.mod", "module x\n")
    _write(project / "a.go", "package main\n")
    _write(project / "b.go", "package main\n")
    _write(project / "tool.py")

    tool = _tools(_scan(root))[str(project)]

    assert tool.entrypoint is None
    assert tool.content_hash is None
    assert tool.language is Language.GO


def test_manifest_entrypoint_missing_falls_back_to_heuristics(root: Path) -> None:
    project = root / "proj"
    _write(project / MANIFEST_FILE_NAME, '[tool]\nentrypoint = "missing.py"\n')
    _write(project / "run.sh", "#!/bin/sh\n")

    tool = _tools(_scan(root))[str(project)]

    assert tool.entrypoint == PurePosixPath("run.sh")
    assert tool.language is Language.SHELL


def test_scan_root_with_manifest_is_itself_a_tool(root: Path) -> None:
    _write(root / MANIFEST_FILE_NAME, '[tool]\nentrypoint = "main.py"\n')
    _write(root / "main.py")

    tools = _tools(_scan(root))

    assert set(tools) == {str(root)}
    assert tools[str(root)].category_hint == "arsenal"


def test_scan_root_with_project_markers_is_not_collapsed(root: Path) -> None:
    _write(root / "Makefile", "all:\n")
    script = _write(root / "tool.py")

    assert set(_tools(_scan(root))) == {str(script)}


@POSIX_ONLY
def test_symlinks_are_not_followed_by_default(root: Path, tmp_path: Path) -> None:
    outside = _write(tmp_path / "outside" / "evil.py")
    link = root / "evil.py"
    link.symlink_to(outside)
    directory_link = root / "linked-dir"
    directory_link.symlink_to(outside.parent, target_is_directory=True)

    events = _scan(root)

    assert _tools(events) == {}
    assert sorted(_skipped(events, SkipReason.SYMLINK)) == sorted([link, directory_link])


@POSIX_ONLY
def test_symlink_cycle_is_detected_when_following(root: Path) -> None:
    nested = root / "a" / "b"
    nested.mkdir(parents=True)
    _write(nested / "tool.py")
    (nested / "loop").symlink_to(root / "a", target_is_directory=True)

    events = _scan(root, ScanOptions(follow_symlinks=True))

    assert _skipped(events, SkipReason.CYCLE) == [nested / "loop"]
    assert set(_tools(events)) == {str(nested / "tool.py")}


@POSIX_ONLY
def test_followed_file_symlink_is_hashed_by_target(root: Path, tmp_path: Path) -> None:
    outside = _write(tmp_path / "outside" / "real.py", "print('real')\n")
    link = root / "linked.py"
    link.symlink_to(outside)

    tool = _tools(_scan(root, ScanOptions(follow_symlinks=True)))[str(link)]

    assert tool.content_hash is not None
    assert tool.content_hash.hexdigest == hashlib.sha256(b"print('real')\n").hexdigest()


@POSIX_ONLY
def test_permission_denied_directory_is_skipped(root: Path) -> None:
    if os.geteuid() == 0:
        pytest.skip("root ignora permissões de diretório")
    locked = root / "locked"
    _write(locked / "tool.py")
    visible = _write(root / "visible.py")
    locked.chmod(0o000)
    try:
        events = _scan(root)
    finally:
        locked.chmod(0o700)

    assert _skipped(events, SkipReason.PERMISSION_DENIED) == [locked]
    assert set(_tools(events)) == {str(visible)}


def test_ignored_names_are_reported_and_not_traversed(root: Path) -> None:
    _write(root / "node_modules" / "lib.js")
    _write(root / "custom" / "tool.py")
    kept = _write(root / "kept" / "tool.py")

    options = ScanOptions(ignored_names=frozenset({"node_modules", "custom"}))
    events = _scan(root, options)

    assert sorted(_skipped(events, SkipReason.IGNORED)) == sorted([root / "node_modules", root / "custom"])
    assert set(_tools(events)) == {str(kept)}


def test_depth_limit_is_respected(root: Path) -> None:
    shallow = _write(root / "a" / "b" / "ok.py")
    _write(root / "a" / "b" / "c" / "deep.py")

    events = _scan(root, ScanOptions(max_depth=2))

    assert _skipped(events, SkipReason.DEPTH_LIMIT) == [root / "a" / "b" / "c"]
    assert set(_tools(events)) == {str(shallow)}


def test_large_file_is_skipped_without_hash(root: Path) -> None:
    big = _write(root / "big.py", "x" * 200)
    small = _write(root / "small.py", "x")

    events = _scan(root, ScanOptions(max_hash_bytes=100))

    assert _skipped(events, SkipReason.TOO_LARGE) == [big]
    assert set(_tools(events)) == {str(small)}


def test_cancel_stops_scan(root: Path) -> None:
    for index in range(30):
        _write(root / f"dir{index:02d}" / "tool.py")
    token = CancelToken()
    discovered = 0

    for event in _scanner().scan(root, ScanOptions(), token):
        if isinstance(event, ToolDiscovered):
            discovered += 1
            token.cancelled = True

    assert discovered == 1


def test_progress_is_emitted_periodically_and_at_end(root: Path) -> None:
    for index in range(450):
        _write(root / f"note{index:03d}.txt", "x")

    events = _scan(root)
    progress = [event for event in events if isinstance(event, ScanProgress)]

    assert len(progress) == 3
    assert progress[-1] == ScanProgress(directories_visited=1, files_seen=450)
    assert events[-1] == progress[-1]


def test_scan_of_missing_root_reports_failure(tmp_path: Path) -> None:
    events = _scan(tmp_path / "missing")

    assert len(events) == 1
    assert isinstance(events[0], ScanFailed)


def test_scan_is_deterministic(root: Path) -> None:
    for name in ("b.py", "a.py", "c.sh"):
        _write(root / "scripts" / name)

    first = [event for event in _scan(root) if isinstance(event, ToolDiscovered)]
    second = [event for event in _scan(root) if isinstance(event, ToolDiscovered)]

    assert first == second
    assert [event.tool.name for event in first] == ["a.py", "b.py", "c.sh"]


class TestValidateRoot:
    def test_returns_resolved_directory(self, root: Path) -> None:
        assert _scanner().validate_root(root / ".") == root

    def test_rejects_missing_directory(self, tmp_path: Path) -> None:
        with pytest.raises(DomainValidationError, match="não existe"):
            _scanner().validate_root(tmp_path / "missing")

    def test_rejects_regular_file(self, tmp_path: Path) -> None:
        target = _write(tmp_path / "file.py")
        with pytest.raises(DomainValidationError, match="não é um diretório"):
            _scanner().validate_root(target)

    def test_rejects_filesystem_root(self, tmp_path: Path) -> None:
        with pytest.raises(DomainValidationError, match="raiz do sistema"):
            _scanner().validate_root(Path(tmp_path.anchor))

    @POSIX_ONLY
    def test_rejects_unreadable_directory(self, tmp_path: Path) -> None:
        if os.geteuid() == 0:
            pytest.skip("root ignora permissões de diretório")
        locked = tmp_path / "locked"
        locked.mkdir()
        locked.chmod(0o000)
        try:
            with pytest.raises(DomainValidationError, match="Sem permissão"):
                _scanner().validate_root(locked)
        finally:
            locked.chmod(0o700)

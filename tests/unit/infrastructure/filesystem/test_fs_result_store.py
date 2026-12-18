from __future__ import annotations

import os
import stat
from datetime import timedelta
from pathlib import Path

import pytest

from atrox.infrastructure.filesystem.result_store import STALE_AFTER_SECONDS, FileResultStore
from tests.fakes import FixedClock

pytestmark = pytest.mark.unit

requires_posix = pytest.mark.skipif(os.name != "posix", reason="requer recursos POSIX")


@pytest.fixture
def directory(tmp_path: Path) -> Path:
    return tmp_path / "results"


@pytest.fixture
def store(directory: Path, clock: FixedClock) -> FileResultStore:
    return FileResultStore(directory, clock)


def test_prepare_creates_empty_unique_file_inside_directory(store: FileResultStore, directory: Path) -> None:
    first = store.prepare("tool-7")
    second = store.prepare("tool-7")

    assert first != second
    assert first.parent == directory.resolve()
    assert first.name.startswith("tool-7-")
    assert first.suffix == ".json"
    assert first.read_bytes() == b""


@requires_posix
def test_prepare_uses_private_permissions(store: FileResultStore, directory: Path) -> None:
    path = store.prepare("tool")

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(directory.stat().st_mode) == 0o700


def test_collect_returns_content_and_removes_file(store: FileResultStore) -> None:
    path = store.prepare("tool")
    path.write_bytes(b'{"SHA-256": "abc"}')

    assert store.collect(path, 1_024) == b'{"SHA-256": "abc"}'
    assert not path.exists()


def test_collect_reads_at_most_the_limit(store: FileResultStore) -> None:
    path = store.prepare("tool")
    path.write_bytes(b"x" * 10_000)

    assert store.collect(path, 100) == b"x" * 100
    assert not path.exists()


def test_collect_of_removed_file_is_none(store: FileResultStore) -> None:
    path = store.prepare("tool")
    path.unlink()

    assert store.collect(path, 1_024) is None


def test_collect_refuses_paths_outside_directory_and_keeps_them(store: FileResultStore, tmp_path: Path) -> None:
    outside = tmp_path / "evidencia.json"
    outside.write_text("{}", encoding="utf-8")

    assert store.collect(outside, 1_024) is None
    assert outside.exists()


@requires_posix
def test_collect_does_not_follow_symbolic_link_and_removes_it(store: FileResultStore, tmp_path: Path) -> None:
    target = tmp_path / "segredo.txt"
    target.write_text("conteudo sensivel", encoding="utf-8")
    path = store.prepare("tool")
    path.unlink()
    path.symlink_to(target)

    assert store.collect(path, 1_024) is None
    assert not path.is_symlink()
    assert target.read_text(encoding="utf-8") == "conteudo sensivel"


@requires_posix
def test_collect_does_not_block_on_named_pipe(store: FileResultStore) -> None:
    path = store.prepare("tool")
    path.unlink()
    os.mkfifo(path)

    assert store.collect(path, 1_024) is None
    assert not path.exists()


def test_prepare_purges_only_stale_files(store: FileResultStore, directory: Path, clock: FixedClock) -> None:
    stale = store.prepare("antigo")
    recent = store.prepare("recente")
    old_moment = (clock.now() - timedelta(seconds=STALE_AFTER_SECONDS + 60)).timestamp()
    os.utime(stale, (old_moment, old_moment))
    now_moment = clock.now().timestamp()
    os.utime(recent, (now_moment, now_moment))

    store.prepare("novo")

    assert not stale.exists()
    assert recent.exists()

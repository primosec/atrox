from __future__ import annotations

import os
import stat
import threading
from pathlib import Path

import pytest

from atrox.domain.value_objects import OutputStream
from atrox.infrastructure.filesystem.execution_log_store import FileExecutionLogStore, sanitize_log_name
from tests.fakes import FixedClock

pytestmark = pytest.mark.unit


@pytest.fixture
def store(tmp_path: Path, clock: FixedClock) -> FileExecutionLogStore:
    return FileExecutionLogStore(tmp_path / "executions", clock)


def test_create_names_file_with_utc_timestamp(store: FileExecutionLogStore) -> None:
    writer = store.create("tool-7")
    writer.close()

    assert writer.path.name == "20260115T120000000000Z-tool-7.log"
    assert writer.path.exists()


@pytest.mark.skipif(os.name != "posix", reason="requer permissões POSIX")
def test_create_makes_private_file(store: FileExecutionLogStore) -> None:
    writer = store.create("tool")
    writer.close()

    assert stat.S_IMODE(writer.path.stat().st_mode) == 0o600


def test_create_never_reuses_existing_file(store: FileExecutionLogStore) -> None:
    first = store.create("tool")
    second = store.create("tool")
    first.close()
    second.close()

    assert first.path != second.path


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("tool-1", "tool-1"),
        ("../../etc/passwd", "etc-passwd"),
        ("a b/c", "a-b-c"),
        ("", "execution"),
        ("...", "execution"),
    ],
)
def test_sanitize_log_name(raw: str, expected: str) -> None:
    assert sanitize_log_name(raw) == expected


def test_write_prefixes_each_line_by_stream(store: FileExecutionLogStore) -> None:
    writer = store.create("tool")
    writer.write(OutputStream.STDOUT, "one\ntwo\n")
    writer.write(OutputStream.STDERR, "err\n")
    writer.close()

    assert writer.path.read_text(encoding="utf-8") == "[stdout] one\n[stdout] two\n[stderr] err\n"


def test_write_handles_lines_split_across_chunks(store: FileExecutionLogStore) -> None:
    writer = store.create("tool")
    writer.write(OutputStream.STDOUT, "hel")
    writer.write(OutputStream.STDOUT, "lo\nwor")
    writer.write(OutputStream.STDOUT, "ld\n")
    writer.close()

    assert writer.path.read_text(encoding="utf-8") == "[stdout] hello\n[stdout] world\n"


def test_write_separates_interleaved_partial_lines(store: FileExecutionLogStore) -> None:
    writer = store.create("tool")
    writer.write(OutputStream.STDOUT, "partial")
    writer.write(OutputStream.STDERR, "error\n")
    writer.write(OutputStream.STDOUT, "tail")
    writer.close()

    assert writer.path.read_text(encoding="utf-8") == "[stdout] partial\n[stderr] error\n[stdout] tail\n"


def test_close_is_idempotent_and_ignores_later_writes(store: FileExecutionLogStore) -> None:
    writer = store.create("tool")
    writer.write(OutputStream.STDOUT, "line\n")
    writer.close()
    writer.close()
    writer.write(OutputStream.STDOUT, "ignored\n")

    assert writer.path.read_text(encoding="utf-8") == "[stdout] line\n"


def test_concurrent_writes_keep_lines_intact(store: FileExecutionLogStore) -> None:
    writer = store.create("tool")

    def produce(stream: OutputStream) -> None:
        for index in range(200):
            writer.write(stream, f"{stream.value}-{index}\n")

    threads = [threading.Thread(target=produce, args=(stream,)) for stream in OutputStream]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    writer.close()

    lines = writer.path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 400
    assert all(line == f"[{line[1:7]}] {line[1:7]}-{line.rsplit('-', 1)[1]}" for line in lines)


def test_read_tail_returns_whole_small_log(store: FileExecutionLogStore) -> None:
    writer = store.create("tool")
    writer.write(OutputStream.STDOUT, "primeira\nsegunda\n")
    writer.close()

    assert store.read_tail(writer.path, 1_024) == "[stdout] primeira\n[stdout] segunda\n"


def test_read_tail_drops_partial_first_line(store: FileExecutionLogStore) -> None:
    writer = store.create("tool")
    writer.write(OutputStream.STDOUT, "".join(f"linha {index}\n" for index in range(100)))
    writer.close()

    tail = store.read_tail(writer.path, 64)

    assert tail is not None
    assert tail.endswith("[stdout] linha 99\n")
    assert tail.startswith("[stdout] ")
    assert len(tail.encode("utf-8")) <= 64


def test_read_tail_refuses_files_outside_log_directory(store: FileExecutionLogStore, tmp_path: Path) -> None:
    outside = tmp_path / "segredo.txt"
    outside.write_text("conteudo", encoding="utf-8")

    assert store.read_tail(outside, 1_024) is None


def test_read_tail_of_missing_file_is_none(store: FileExecutionLogStore, tmp_path: Path) -> None:
    assert store.read_tail(tmp_path / "executions" / "inexistente.log", 1_024) is None


@pytest.mark.skipif(os.name != "posix", reason="requer links simbólicos POSIX")
def test_read_tail_does_not_follow_symbolic_links(store: FileExecutionLogStore, tmp_path: Path) -> None:
    writer = store.create("tool")
    writer.close()
    target = writer.path.parent / "alvo.log"
    target.write_text("dados\n", encoding="utf-8")
    link = writer.path.parent / "link.log"
    link.symlink_to(target)

    assert store.read_tail(link, 1_024) is None

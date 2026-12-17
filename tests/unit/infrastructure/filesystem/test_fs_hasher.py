from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from atrox.infrastructure.filesystem.hasher import Sha256FileHasher

pytestmark = pytest.mark.unit

POSIX_ONLY = pytest.mark.skipif(os.name != "posix", reason="requer recursos POSIX")


def test_hashes_regular_file_with_sha256(tmp_path: Path) -> None:
    target = tmp_path / "tool.py"
    target.write_bytes(b"print('ok')\n")

    result = Sha256FileHasher().hash_file(target, max_bytes=1_024)

    assert result is not None
    assert result.algorithm == "sha256"
    assert result.hexdigest == hashlib.sha256(b"print('ok')\n").hexdigest()


def test_hashes_file_larger_than_one_chunk(tmp_path: Path) -> None:
    content = os.urandom(3 * 1_024 * 1_024 + 17)
    target = tmp_path / "large.bin"
    target.write_bytes(content)

    result = Sha256FileHasher().hash_file(target, max_bytes=len(content))

    assert result is not None
    assert result.hexdigest == hashlib.sha256(content).hexdigest()


def test_returns_none_when_file_exceeds_limit(tmp_path: Path) -> None:
    target = tmp_path / "big.py"
    target.write_bytes(b"x" * 100)

    assert Sha256FileHasher().hash_file(target, max_bytes=99) is None


def test_returns_none_for_directory(tmp_path: Path) -> None:
    assert Sha256FileHasher().hash_file(tmp_path, max_bytes=1_024) is None


def test_returns_none_for_missing_file(tmp_path: Path) -> None:
    assert Sha256FileHasher().hash_file(tmp_path / "missing", max_bytes=1_024) is None


@POSIX_ONLY
def test_returns_none_for_symlink(tmp_path: Path) -> None:
    real = tmp_path / "real.py"
    real.write_text("print(1)\n")
    link = tmp_path / "link.py"
    link.symlink_to(real)

    assert Sha256FileHasher().hash_file(link, max_bytes=1_024) is None


@POSIX_ONLY
def test_returns_none_for_fifo_without_blocking(tmp_path: Path) -> None:
    fifo = tmp_path / "pipe"
    os.mkfifo(fifo)

    assert Sha256FileHasher().hash_file(fifo, max_bytes=1_024) is None


@POSIX_ONLY
def test_returns_none_without_read_permission(tmp_path: Path) -> None:
    if os.geteuid() == 0:
        pytest.skip("root ignora permissões de arquivo")
    target = tmp_path / "secret.py"
    target.write_text("print(1)\n")
    target.chmod(0o000)
    try:
        assert Sha256FileHasher().hash_file(target, max_bytes=1_024) is None
    finally:
        target.chmod(0o600)

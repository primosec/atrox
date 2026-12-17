from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from atrox.infrastructure.platform.files import replace_with_private_copy

pytestmark = pytest.mark.unit


def test_copy_creates_destination_with_same_content(tmp_path: Path) -> None:
    source = tmp_path / "source.bin"
    source.write_bytes(os.urandom(3 * 1_024 * 1_024 + 7))
    destination = tmp_path / "nested" / "destination.bin"

    replace_with_private_copy(source, destination)

    assert destination.read_bytes() == source.read_bytes()


def test_copy_replaces_existing_destination_without_leftovers(tmp_path: Path) -> None:
    source = tmp_path / "source.bin"
    source.write_bytes(b"novo")
    destination = tmp_path / "destination.bin"
    destination.write_bytes(b"antigo")

    replace_with_private_copy(source, destination)

    assert destination.read_bytes() == b"novo"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["destination.bin", "source.bin"]


def test_failed_copy_keeps_destination_and_removes_temporary(tmp_path: Path) -> None:
    destination = tmp_path / "destination.bin"
    destination.write_bytes(b"intacto")

    with pytest.raises(FileNotFoundError):
        replace_with_private_copy(tmp_path / "missing.bin", destination)

    assert destination.read_bytes() == b"intacto"
    assert [path.name for path in tmp_path.iterdir()] == ["destination.bin"]


@pytest.mark.skipif(os.name != "posix", reason="Permissões POSIX")
def test_copy_is_owner_only(tmp_path: Path) -> None:
    source = tmp_path / "source.bin"
    source.write_bytes(b"dados")
    source.chmod(0o644)
    destination = tmp_path / "destination.bin"

    replace_with_private_copy(source, destination)

    assert stat.S_IMODE(destination.stat().st_mode) == 0o600

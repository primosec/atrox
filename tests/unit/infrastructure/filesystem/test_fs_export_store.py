from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from atrox.domain.errors import DomainValidationError
from atrox.infrastructure.filesystem.export_store import FileExportStore

pytestmark = pytest.mark.unit


def test_write_creates_file_in_directory(tmp_path: Path) -> None:
    store = FileExportStore(tmp_path / "exports")

    path = store.write("catalog-20260101-120000.json", '{"tools": []}')

    assert path == (tmp_path / "exports" / "catalog-20260101-120000.json").resolve()
    assert path.read_text(encoding="utf-8") == '{"tools": []}'


@pytest.mark.skipif(os.name != "posix", reason="requer permissões POSIX")
def test_write_creates_private_file(tmp_path: Path) -> None:
    path = FileExportStore(tmp_path / "exports").write("data.json", "{}")

    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_write_refuses_to_overwrite(tmp_path: Path) -> None:
    store = FileExportStore(tmp_path)
    store.write("data.json", "first")

    with pytest.raises(DomainValidationError, match="já existe"):
        store.write("data.json", "second")
    assert (tmp_path / "data.json").read_text() == "first"


@pytest.mark.parametrize(
    "file_name",
    [
        "",
        ".",
        "..",
        "../escape.json",
        "a/b.json",
        "a\\b.json",
        ".hidden",
        "a..b",
        "with space.json",
        "x" * 300,
        "data.json\n",
    ],
)
def test_write_rejects_unsafe_names(tmp_path: Path, file_name: str) -> None:
    with pytest.raises(DomainValidationError):
        FileExportStore(tmp_path).write(file_name, "x")

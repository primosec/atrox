from __future__ import annotations

import os
from pathlib import Path

import pytest

from exposure_report.domain.errors import FileReadError, OutputDirectoryError, ReportWriteError
from exposure_report.infrastructure.json_directory import LocalJsonDirectory
from exposure_report.infrastructure.report_file import PrivateReportWriter

TOOL_ROOT = Path(__file__).resolve().parent.parent


def test_report_is_new_private_and_never_overwritten(tmp_path: Path) -> None:
    writer = PrivateReportWriter(TOOL_ROOT)
    existing = tmp_path / "relatorio.md"
    existing.write_text("original", encoding="utf-8")

    created = writer.write(tmp_path, "relatorio", "# novo\n")

    assert created.name == "relatorio-2.md"
    assert created.read_text(encoding="utf-8") == "# novo\n"
    assert (created.stat().st_mode & 0o777) == 0o600
    assert existing.read_text(encoding="utf-8") == "original"


def test_dangling_symlink_is_never_followed(tmp_path: Path) -> None:
    target = tmp_path / "fora.md"
    (tmp_path / "relatorio.md").symlink_to(target)

    created = PrivateReportWriter(TOOL_ROOT).write(tmp_path, "relatorio", "x")

    assert created.name == "relatorio-2.md"
    assert not target.exists()


def test_tool_folder_and_links_are_refused(tmp_path: Path) -> None:
    writer = PrivateReportWriter(TOOL_ROOT)
    link = tmp_path / "link"
    link.symlink_to(tmp_path)

    for directory in (TOOL_ROOT, TOOL_ROOT / "exposure_report", link, tmp_path / "inexistente"):
        with pytest.raises(OutputDirectoryError):
            writer.check(directory)
    with pytest.raises(ReportWriteError):
        writer.write(link, "relatorio", "x")


def test_reader_refuses_links_and_special_files(tmp_path: Path) -> None:
    directory = LocalJsonDirectory()
    real = tmp_path / "real.json"
    real.write_text("{}", encoding="utf-8")
    link = tmp_path / "link.json"
    link.symlink_to(real)
    fifo = tmp_path / "fila.json"
    os.mkfifo(fifo)

    assert directory.read(real, max_bytes=10).data == b"{}"
    for path in (link, fifo, tmp_path / "nada.json"):
        with pytest.raises(FileReadError):
            directory.read(path, max_bytes=10)


def test_reader_stops_after_the_limit(tmp_path: Path) -> None:
    path = tmp_path / "grande.json"
    path.write_bytes(b" " * 100)

    content = LocalJsonDirectory().read(path, max_bytes=10)

    assert len(content.data) == 11
    assert content.size == 100


def test_listing_respects_the_entry_limit(tmp_path: Path) -> None:
    for index in range(30):
        (tmp_path / f"{index:02}.json").write_text("{}", encoding="utf-8")

    listing = LocalJsonDirectory().list(tmp_path, max_files=500, max_depth=0, max_entries=10)

    assert len(listing.files) == 10
    assert [item.reason.value for item in listing.skipped] == ["entry_limit"]

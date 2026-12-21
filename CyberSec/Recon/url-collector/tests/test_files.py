from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

import pytest

from tests.fakes import PROTECTED_ROOT
from url_collector.domain.errors import ExportError, InputFileError
from url_collector.infrastructure.export_file import PrivateExportWriter
from url_collector.infrastructure.local_file import LocalTextFileReader

POSIX_ONLY = pytest.mark.skipif(sys.platform == "win32", reason="links, FIFO e permissões do POSIX")


def test_reader_decodes_invalid_utf8(tmp_path: Path) -> None:
    path = tmp_path / "a.txt"
    path.write_bytes(b"https://example.com/\xff\n")

    content = LocalTextFileReader().read(path, max_bytes=1_000)

    assert content.text == "https://example.com/\ufffd\n"
    assert not content.truncated
    assert content.size == 22


def test_reader_truncates_at_the_last_complete_line(tmp_path: Path) -> None:
    path = tmp_path / "a.txt"
    path.write_text("https://example.com/um\nhttps://example.com/dois\n", encoding="utf-8")

    content = LocalTextFileReader().read(path, max_bytes=30)

    assert content.text == "https://example.com/um\n"
    assert content.truncated


@pytest.mark.parametrize("name", ["faltando.txt", "."])
def test_reader_refuses_missing_files_and_directories(tmp_path: Path, name: str) -> None:
    with pytest.raises(InputFileError):
        LocalTextFileReader().check(tmp_path / name)


@POSIX_ONLY
def test_reader_refuses_symlinks(tmp_path: Path) -> None:
    target = tmp_path / "alvo.txt"
    target.write_text("https://example.com/", encoding="utf-8")
    link = tmp_path / "link.txt"
    link.symlink_to(target)

    with pytest.raises(InputFileError, match="link simbólico"):
        LocalTextFileReader().read(link, max_bytes=100)


@POSIX_ONLY
def test_reader_refuses_fifos_without_blocking(tmp_path: Path) -> None:
    fifo = tmp_path / "fila"
    os.mkfifo(fifo)

    with pytest.raises(InputFileError, match="arquivo comum"):
        LocalTextFileReader().read(fifo, max_bytes=100)


@POSIX_ONLY
def test_export_is_private_and_never_overwrites(tmp_path: Path) -> None:
    writer = PrivateExportWriter(PROTECTED_ROOT)

    first = writer.write(tmp_path, "urls-example.com-x", ["https://example.com/a", "https://example.com/b"])
    second = writer.write(tmp_path, "urls-example.com-x", ["https://example.com/c"])

    assert first.name == "urls-example.com-x.txt"
    assert second.name == "urls-example.com-x-2.txt"
    assert first.read_text(encoding="utf-8") == "https://example.com/a\nhttps://example.com/b\n"
    assert stat.S_IMODE(first.stat().st_mode) == 0o600


@POSIX_ONLY
def test_export_does_not_follow_a_planted_link(tmp_path: Path) -> None:
    secret = tmp_path / "segredo"
    secret.write_text("intacto", encoding="utf-8")
    (tmp_path / "urls-x.txt").symlink_to(secret)

    created = PrivateExportWriter(PROTECTED_ROOT).write(tmp_path, "urls-x", ["https://example.com/"])

    assert created.name == "urls-x-2.txt"
    assert secret.read_text(encoding="utf-8") == "intacto"


@POSIX_ONLY
def test_export_directory_rules(tmp_path: Path) -> None:
    writer = PrivateExportWriter(PROTECTED_ROOT)
    link = tmp_path / "link"
    link.symlink_to(tmp_path)
    plain = tmp_path / "arquivo"
    plain.write_text("", encoding="utf-8")

    with pytest.raises(ExportError, match="link simbólico"):
        writer.check(link)
    with pytest.raises(ExportError, match="pasta existente"):
        writer.check(plain)
    with pytest.raises(ExportError, match="inacessível"):
        writer.check(tmp_path / "nada")
    with pytest.raises(ExportError, match="pasta da ferramenta"):
        writer.check(PROTECTED_ROOT / "tests")
    with pytest.raises(ExportError, match="pasta da ferramenta"):
        writer.check(PROTECTED_ROOT)
    writer.check(tmp_path)


@POSIX_ONLY
def test_export_reports_unwritable_directory(tmp_path: Path) -> None:
    locked = tmp_path / "trancada"
    locked.mkdir(mode=0o500)
    if os.access(locked, os.W_OK):
        pytest.skip("usuário com privilégio de escrita em qualquer pasta")

    with pytest.raises(ExportError, match="Não foi possível criar"):
        PrivateExportWriter(PROTECTED_ROOT).write(locked, "urls", ["https://example.com/"])

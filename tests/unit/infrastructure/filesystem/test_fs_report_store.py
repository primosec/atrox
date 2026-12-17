from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from atrox.domain.errors import DomainValidationError, PathOutsideRootError
from atrox.infrastructure.filesystem.report_store import MarkdownReportStore

pytestmark = pytest.mark.unit

POSIX_ONLY = pytest.mark.skipif(os.name != "posix", reason="requer permissões POSIX")


@pytest.fixture
def store(tmp_path: Path) -> MarkdownReportStore:
    return MarkdownReportStore(tmp_path / "reports")


def test_write_creates_markdown_file(store: MarkdownReportStore, tmp_path: Path) -> None:
    path = store.write("20260101-120000-relatorio", "# Título\n")

    assert path == (tmp_path / "reports" / "20260101-120000-relatorio.md").resolve()
    assert path.read_text(encoding="utf-8") == "# Título\n"


@POSIX_ONLY
def test_write_creates_private_file_and_directory(store: MarkdownReportStore, tmp_path: Path) -> None:
    path = store.write("private", "x")

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE((tmp_path / "reports").stat().st_mode) == 0o700


def test_write_never_overwrites(store: MarkdownReportStore) -> None:
    first = store.write("same", "one")
    second = store.write("same", "two")
    third = store.write("same", "three")

    assert first.name == "same.md"
    assert second.name == "same-2.md"
    assert third.name == "same-3.md"
    assert first.read_text() == "one"


@pytest.mark.parametrize("slug", ["", "../escape", "Upper", "a/b", "a b", "-start", "x" * 200, "a\x00b", "slug\n"])
def test_write_rejects_invalid_slug(store: MarkdownReportStore, slug: str) -> None:
    with pytest.raises(DomainValidationError):
        store.write(slug, "x")


def test_read_returns_content(store: MarkdownReportStore) -> None:
    path = store.write("read", "conteúdo\n")

    assert store.read(path) == "conteúdo\n"


def test_read_rejects_path_outside_directory(store: MarkdownReportStore, tmp_path: Path) -> None:
    outside = tmp_path / "outside.md"
    outside.write_text("secret")

    with pytest.raises(PathOutsideRootError):
        store.read(outside)


def test_read_rejects_traversal(store: MarkdownReportStore, tmp_path: Path) -> None:
    store.write("anchor", "x")
    (tmp_path / "secret.md").write_text("secret")

    with pytest.raises(PathOutsideRootError):
        store.read(tmp_path / "reports" / ".." / "secret.md")


@POSIX_ONLY
def test_read_rejects_symlink_escaping_directory(store: MarkdownReportStore, tmp_path: Path) -> None:
    store.write("anchor", "x")
    outside = tmp_path / "outside.md"
    outside.write_text("secret")
    link = tmp_path / "reports" / "link.md"
    link.symlink_to(outside)

    with pytest.raises(PathOutsideRootError):
        store.read(link)


def test_export_to_directory_uses_report_name(store: MarkdownReportStore, tmp_path: Path) -> None:
    path = store.write("export", "# Export\n")
    destination = tmp_path / "out"
    destination.mkdir()

    exported = store.export(path, destination)

    assert exported == destination.resolve() / "export.md"
    assert exported.read_text() == "# Export\n"


def test_export_to_file_path(store: MarkdownReportStore, tmp_path: Path) -> None:
    path = store.write("export", "# Export\n")

    exported = store.export(path, tmp_path / "custom-name.md")

    assert exported.name == "custom-name.md"
    assert exported.read_text() == "# Export\n"


def test_export_refuses_to_overwrite(store: MarkdownReportStore, tmp_path: Path) -> None:
    path = store.write("export", "new")
    existing = tmp_path / "existing.md"
    existing.write_text("old")

    with pytest.raises(DomainValidationError, match="já existe"):
        store.export(path, existing)
    assert existing.read_text() == "old"


def test_export_refuses_missing_parent(store: MarkdownReportStore, tmp_path: Path) -> None:
    path = store.write("export", "x")

    with pytest.raises(DomainValidationError, match="não existe"):
        store.export(path, tmp_path / "missing" / "out.md")


def test_export_rejects_source_outside_directory(store: MarkdownReportStore, tmp_path: Path) -> None:
    outside = tmp_path / "outside.md"
    outside.write_text("x")

    with pytest.raises(PathOutsideRootError):
        store.export(outside, tmp_path / "copy.md")

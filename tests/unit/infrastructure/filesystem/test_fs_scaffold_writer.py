from __future__ import annotations

import os
import stat
from datetime import date
from pathlib import Path

import pytest

from atrox.application.scaffold import ENTRYPOINT_NAME, render_tool_files
from atrox.domain.entities import MANIFEST_FILE_NAME, ScaffoldFile, ToolBlueprint, ToolDiscovered
from atrox.domain.entities.discovery import ScanOptions
from atrox.domain.errors import DuplicateEntityError, ScaffoldError
from atrox.domain.value_objects import Language, SemanticVersion
from atrox.infrastructure.filesystem import scaffold_writer
from atrox.infrastructure.filesystem.hasher import Sha256FileHasher
from atrox.infrastructure.filesystem.scaffold_writer import FileToolScaffoldWriter
from atrox.infrastructure.filesystem.scanner import FilesystemScanner

pytestmark = pytest.mark.unit

POSIX_ONLY = pytest.mark.skipif(os.name != "posix", reason="requer recursos POSIX")


class CancelToken:
    cancelled = False


def blueprint(folder_name: str = "hash_identifier") -> ToolBlueprint:
    return ToolBlueprint(
        category="forensics",
        folder_name=folder_name,
        display_name="Hash Identifier",
        description='Calcula hashes "SHA-256" de C:\\amostras',
        suggested_profile="host-safe",
        minimum_atrox_version=SemanticVersion(0, 1, 0),
        created_on=date(2026, 12, 18),
    )


def files() -> tuple[ScaffoldFile, ...]:
    return render_tool_files(blueprint())


def tree(root: Path) -> set[str]:
    return {str(path.relative_to(root)) for path in root.rglob("*")}


@pytest.fixture
def writer() -> FileToolScaffoldWriter:
    return FileToolScaffoldWriter()


def test_writes_every_file_inside_a_new_category_folder(writer: FileToolScaffoldWriter, tmp_path: Path) -> None:
    location = writer.write(tmp_path, "Forensics", "hash_identifier", files())

    assert location == tmp_path / "Forensics" / "hash_identifier"
    for file in files():
        assert (location / file.path).read_text(encoding="utf-8") == file.content


@POSIX_ONLY
def test_generated_files_are_not_executable_or_world_writable(writer: FileToolScaffoldWriter, tmp_path: Path) -> None:
    location = writer.write(tmp_path, "Forensics", "hash_identifier", files())

    for path in (location / ENTRYPOINT_NAME, location / MANIFEST_FILE_NAME):
        mode = stat.S_IMODE(path.stat().st_mode)
        assert not mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH | stat.S_IWOTH)
    assert not stat.S_IMODE(location.stat().st_mode) & stat.S_IWOTH


def test_reuses_existing_category_folder_without_touching_other_tools(
    writer: FileToolScaffoldWriter, tmp_path: Path
) -> None:
    neighbour = tmp_path / "Forensics" / "outra" / "main.py"
    neighbour.parent.mkdir(parents=True)
    neighbour.write_text("conteudo", encoding="utf-8")

    writer.write(tmp_path, "Forensics", "hash_identifier", files())

    assert neighbour.read_text(encoding="utf-8") == "conteudo"


def test_existing_tool_folder_is_never_overwritten(writer: FileToolScaffoldWriter, tmp_path: Path) -> None:
    existing = tmp_path / "Forensics" / "hash_identifier"
    existing.mkdir(parents=True)
    (existing / "main.py").write_text("original", encoding="utf-8")

    with pytest.raises(DuplicateEntityError, match="Pasta da ferramenta"):
        writer.write(tmp_path, "Forensics", "hash_identifier", files())

    assert tree(existing) == {"main.py"}
    assert (existing / "main.py").read_text(encoding="utf-8") == "original"


@POSIX_ONLY
def test_refuses_category_folder_that_is_a_symlink(writer: FileToolScaffoldWriter, tmp_path: Path) -> None:
    outside = tmp_path / "fora"
    outside.mkdir()
    root = tmp_path / "raiz"
    root.mkdir()
    (root / "Forensics").symlink_to(outside, target_is_directory=True)

    with pytest.raises(ScaffoldError, match="não é um diretório comum"):
        writer.write(root, "Forensics", "hash_identifier", files())

    assert list(outside.iterdir()) == []


def test_refuses_category_path_that_is_a_file(writer: FileToolScaffoldWriter, tmp_path: Path) -> None:
    (tmp_path / "Forensics").write_text("arquivo", encoding="utf-8")

    with pytest.raises(ScaffoldError, match="não é um diretório comum"):
        writer.write(tmp_path, "Forensics", "hash_identifier", files())


def test_failure_mid_write_removes_only_what_was_created(
    writer: FileToolScaffoldWriter, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    category = tmp_path / "Forensics"
    category.mkdir()
    (category / "outra").mkdir()
    calls: list[Path] = []
    original = scaffold_writer.write_new_file

    def failing_write(path: Path, data: bytes, mode: int) -> None:
        calls.append(path)
        if len(calls) == 4:
            raise OSError(28, "No space left on device", str(path))
        original(path, data, mode)

    monkeypatch.setattr(scaffold_writer, "write_new_file", failing_write)

    with pytest.raises(ScaffoldError, match="No space left on device"):
        writer.write(tmp_path, "Forensics", "hash_identifier", files())

    assert tree(tmp_path) == {"Forensics", "Forensics/outra"}


def test_failure_in_new_category_removes_the_category_too(
    writer: FileToolScaffoldWriter, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupted(path: Path, data: bytes, mode: int) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(scaffold_writer, "write_new_file", interrupted)

    with pytest.raises(KeyboardInterrupt):
        writer.write(tmp_path, "Forensics", "hash_identifier", files())

    assert tree(tmp_path) == set()


def test_category_folders_lists_only_visible_real_directories(writer: FileToolScaffoldWriter, tmp_path: Path) -> None:
    (tmp_path / "Recon").mkdir()
    (tmp_path / "forensics").mkdir()
    (tmp_path / ".oculta").mkdir()
    (tmp_path / "notas.txt").write_text("x", encoding="utf-8")
    if os.name == "posix":
        (tmp_path / "Link").symlink_to(tmp_path / "Recon", target_is_directory=True)

    assert writer.category_folders(tmp_path) == ("Recon", "forensics")


def test_occupied_finds_same_folder_name_in_any_category(writer: FileToolScaffoldWriter, tmp_path: Path) -> None:
    (tmp_path / "Recon" / "hash_identifier").mkdir(parents=True)
    (tmp_path / "Scripts").mkdir()
    (tmp_path / "Scripts" / "hash_identifier").write_text("x", encoding="utf-8")
    (tmp_path / "Forensics").mkdir()

    assert writer.occupied(tmp_path, "hash_identifier") == (
        tmp_path / "Recon" / "hash_identifier",
        tmp_path / "Scripts" / "hash_identifier",
    )
    assert writer.occupied(tmp_path, "livre") == ()


@POSIX_ONLY
def test_occupied_detects_dangling_symlink(writer: FileToolScaffoldWriter, tmp_path: Path) -> None:
    (tmp_path / "Recon").mkdir()
    (tmp_path / "Recon" / "hash_identifier").symlink_to(tmp_path / "inexistente")

    assert writer.occupied(tmp_path, "hash_identifier") == (tmp_path / "Recon" / "hash_identifier",)


def test_unreadable_root_is_reported(writer: FileToolScaffoldWriter, tmp_path: Path) -> None:
    with pytest.raises(ScaffoldError, match="Não foi possível ler a pasta raiz"):
        writer.category_folders(tmp_path / "inexistente")


def test_generated_tool_is_cataloged_by_the_real_scanner_without_warnings(
    writer: FileToolScaffoldWriter, tmp_path: Path
) -> None:
    writer.write(tmp_path, "Forensics", "hash_identifier", files())

    events = list(FilesystemScanner(Sha256FileHasher()).scan(tmp_path, ScanOptions(), CancelToken()))

    discovered = [event.tool for event in events if isinstance(event, ToolDiscovered)]
    assert len(discovered) == 1
    tool = discovered[0]
    assert tool.source_path == tmp_path / "Forensics" / "hash_identifier"
    assert tool.language is Language.PYTHON
    assert tool.manifest is not None
    assert tool.manifest.warnings == ()
    assert tool.manifest.tool_id == "forensics.hash_identifier"
    assert tool.manifest.output_format == "json"
    assert [parameter.name for parameter in tool.manifest.parameters] == ["target"]

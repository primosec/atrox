from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = pytest.mark.unit

PROJECT_ROOT = Path(__file__).resolve().parents[3]
RELEASE_SCRIPT = PROJECT_ROOT / "packaging" / "release_check.py"

CORE_CHANGELOG = """# Changelog

## [Não lançado]

## [0.2.0] - 2027-01-10

### Adicionado

- Novidade.

## [0.1.0] - 2026-12-17

- Primeira.

[Não lançado]: https://example.invalid/compare/v0.2.0...HEAD
"""

TOOL_CHANGELOG = """# Changelog

## [Não lançado]

## [1.2.3] - 2027-01-11

### Corrigido

- Ajuste.

[1.2.3]: https://example.invalid/releases/tag/scanner/v1.2.3
"""


@pytest.fixture(scope="module")
def release() -> ModuleType:
    spec = importlib.util.spec_from_file_location("atrox_packaging_release_check", RELEASE_SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _write_core(
    root: Path, *, pyproject: str = "0.2.0", module: str = "0.2.0", changelog: str = CORE_CHANGELOG
) -> None:
    (root / "src" / "atrox").mkdir(parents=True)
    (root / "pyproject.toml").write_text(f'[project]\nname = "atrox"\nversion = "{pyproject}"\n', encoding="utf-8")
    (root / "src" / "atrox" / "__init__.py").write_text(f'__version__ = "{module}"\n', encoding="utf-8")
    (root / "CHANGELOG.md").write_text(changelog, encoding="utf-8")


def _write_tool(root: Path, category: str, name: str, version: str, changelog: str | None = TOOL_CHANGELOG) -> Path:
    directory = root / "CyberSec" / category / name
    directory.mkdir(parents=True)
    manifest = f'[tool]\nname = "Scanner"\nversion = "{version}"\nentrypoint = "main.py"\n'
    (directory / "atrox-tool.toml").write_text(manifest, encoding="utf-8")
    if changelog is not None:
        (directory / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
    return directory


def test_consistent_repository_passes(release: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write_core(tmp_path)
    _write_tool(tmp_path, "Network", "scanner", "1.2.3")

    assert release.main(["--root", str(tmp_path), "versions"]) == 0
    output = capsys.readouterr().out
    assert "ATROX 0.2.0 (tag v0.2.0)" in output
    assert "Scanner 1.2.3 (tag scanner/v1.2.3)" in output


def test_core_version_mismatch_is_reported(
    release: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_core(tmp_path, module="0.1.0")

    assert release.main(["--root", str(tmp_path), "versions"]) == 1
    assert "pyproject.toml tem 0.2.0 e src/atrox/__init__.py tem 0.1.0" in capsys.readouterr().err


def test_unreleased_core_version_is_reported(
    release: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_core(tmp_path, pyproject="0.3.0", module="0.3.0")

    assert release.main(["--root", str(tmp_path), "versions"]) == 1
    assert "sem a seção '## [0.3.0] - AAAA-MM-DD'" in capsys.readouterr().err


def test_tool_problems_are_reported(release: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write_core(tmp_path)
    _write_tool(tmp_path, "Network", "scanner", "1.2")
    _write_tool(tmp_path, "Recon", "lookup", "0.1.0", changelog=None)

    assert release.main(["--root", str(tmp_path), "versions"]) == 1
    errors = capsys.readouterr().err
    assert "versão '1.2' fora do formato X.Y.Z" in errors
    assert "CHANGELOG.md ausente" in errors


def test_duplicated_tool_folder_names_are_rejected(
    release: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_core(tmp_path)
    _write_tool(tmp_path, "Network", "scanner", "1.2.3")
    _write_tool(tmp_path, "Recon", "scanner", "1.2.3")

    assert release.main(["--root", str(tmp_path), "versions"]) == 1
    assert "mesmo nome em categorias diferentes: scanner" in capsys.readouterr().err


def test_core_tag_writes_notes_of_that_version_only(
    release: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_core(tmp_path)
    notes = tmp_path / "notes.md"

    assert release.main(["--root", str(tmp_path), "tag", "v0.2.0", "--notes-file", str(notes)]) == 0
    assert notes.read_text(encoding="utf-8") == "### Adicionado\n\n- Novidade.\n"
    assert capsys.readouterr().out.splitlines() == ["title=ATROX 0.2.0", "prerelease=true"]


def test_tool_tag_stops_before_link_references(
    release: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_core(tmp_path)
    _write_tool(tmp_path, "Network", "scanner", "1.2.3")
    notes = tmp_path / "notes.md"

    assert release.main(["--root", str(tmp_path), "tag", "scanner/v1.2.3", "--notes-file", str(notes)]) == 0
    assert notes.read_text(encoding="utf-8") == "### Corrigido\n\n- Ajuste.\n"
    assert capsys.readouterr().out.splitlines() == ["title=Scanner 1.2.3", "prerelease=false"]


def test_tag_that_does_not_match_versions_is_rejected(
    release: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_core(tmp_path)
    notes = tmp_path / "notes.md"

    assert release.main(["--root", str(tmp_path), "tag", "v0.1.0", "--notes-file", str(notes)]) == 1
    assert "Tags válidas agora: v0.2.0" in capsys.readouterr().err
    assert not notes.exists()


def test_empty_release_section_is_rejected(
    release: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_core(tmp_path, changelog="## [Não lançado]\n\n## [0.2.0] - 2027-01-10\n\n## [0.1.0] - 2026-12-17\n")

    assert release.main(["--root", str(tmp_path), "tag", "v0.2.0", "--notes-file", str(tmp_path / "n.md")]) == 1
    assert "está vazia" in capsys.readouterr().err


def test_real_repository_versions_are_consistent(release: ModuleType) -> None:
    assert release.main(["--root", str(PROJECT_ROOT), "versions"]) == 0

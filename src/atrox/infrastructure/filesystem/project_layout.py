from __future__ import annotations

from pathlib import Path

from atrox.domain.entities import MANIFEST_FILE_NAME
from atrox.domain.value_objects import Language

PROJECT_MARKER_FILES: frozenset[str] = frozenset(
    {
        "pyproject.toml",
        "setup.py",
        "requirements.txt",
        "package.json",
        "Cargo.toml",
        "go.mod",
        "Gemfile",
        "pom.xml",
        "build.gradle",
        "Makefile",
    }
)

ENTRYPOINT_MARKER_FILES: frozenset[str] = frozenset({"main.py", "__main__.py", "run.sh", "main.go", "index.js"})

ENTRYPOINT_CANDIDATES: tuple[str, ...] = (
    "main.py",
    "__main__.py",
    "app.py",
    "run.py",
    "cli.py",
    "run.sh",
    "main.sh",
    "start.sh",
    "index.js",
    "main.js",
    "cli.js",
    "main.rb",
    "main.ps1",
    "run.ps1",
    "main.go",
    "src/main.py",
    "src/main.rs",
)


def is_project_directory(names: frozenset[str], *, is_scan_root: bool) -> bool:
    if MANIFEST_FILE_NAME in names:
        return True
    if is_scan_root:
        return False
    return not names.isdisjoint(PROJECT_MARKER_FILES) or not names.isdisjoint(ENTRYPOINT_MARKER_FILES)


def is_tool_language(language: Language) -> bool:
    return language.is_source_code or language is Language.BINARY


def category_hint(root: Path, path: Path) -> str:
    relative_parts = path.relative_to(root).parts
    if len(relative_parts) <= 1:
        return root.name.lower()
    return relative_parts[0].lower()

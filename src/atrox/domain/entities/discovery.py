from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path, PurePath

from atrox.domain.entities.parameter import ToolParameter
from atrox.domain.value_objects import ContentHash, Language

MANIFEST_FILE_NAME = "atrox-tool.toml"


class SkipReason(StrEnum):
    SYMLINK = "symlink"
    IGNORED = "ignored"
    PERMISSION_DENIED = "permission_denied"
    CYCLE = "cycle"
    TOO_LARGE = "too_large"
    NOT_REGULAR = "not_regular"
    DEPTH_LIMIT = "depth_limit"
    INVALID_MANIFEST = "invalid_manifest"


@dataclass(frozen=True, slots=True)
class ToolManifest:
    tool_id: str = ""
    name: str = ""
    description: str = ""
    version: str = ""
    category: str = ""
    language: str = ""
    entrypoint: str = ""
    tags: tuple[str, ...] = ()
    profile: str = ""
    requires_confirmation: bool = True
    minimum_atrox_version: str = ""
    parameters: tuple[ToolParameter, ...] = ()
    output_format: str = ""
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class DiscoveredTool:
    source_path: Path
    root_path: Path
    name: str
    language: Language
    entrypoint: PurePath | None = None
    category_hint: str | None = None
    is_binary: bool = False
    content_hash: ContentHash | None = None
    manifest: ToolManifest | None = None
    size_bytes: int = 0
    files_count: int = 0


@dataclass(frozen=True, slots=True)
class ScanOptions:
    ignored_names: frozenset[str] = field(
        default_factory=lambda: frozenset(
            {".git", "node_modules", ".venv", "venv", "__pycache__", ".cache", ".mypy_cache", ".pytest_cache", ".tox"}
        )
    )
    follow_symlinks: bool = False
    max_hash_bytes: int = 64 * 1_024 * 1_024
    max_depth: int = 12


@dataclass(frozen=True, slots=True)
class ToolDiscovered:
    tool: DiscoveredTool


@dataclass(frozen=True, slots=True)
class PathSkipped:
    path: Path
    reason: SkipReason


@dataclass(frozen=True, slots=True)
class ScanProgress:
    directories_visited: int
    files_seen: int


@dataclass(frozen=True, slots=True)
class ScanFailed:
    path: Path
    message: str


@dataclass(frozen=True, slots=True)
class ScanWarning:
    path: Path
    message: str


ScanEvent = ToolDiscovered | PathSkipped | ScanProgress | ScanFailed | ScanWarning

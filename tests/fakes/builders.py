from __future__ import annotations

import hashlib
from dataclasses import replace
from pathlib import Path, PurePath
from typing import Any

from atrox.domain.entities import DiscoveredTool, Tool, ToolManifest
from atrox.domain.value_objects import ContentHash, Language

STRONG_PASSWORD = "Atrox-Lab-2026!"
OTHER_STRONG_PASSWORD = "Outra-Senha-Forte-99"


def content_hash(seed: str) -> ContentHash:
    return ContentHash.sha256(hashlib.sha256(seed.encode("utf-8")).hexdigest())


def make_tool(root: Path, **overrides: Any) -> Tool:
    tool = Tool(
        name="scanner-web",
        root_path=root,
        language=Language.PYTHON,
        entrypoint=PurePath("main.py"),
        source_path=root,
    )
    return replace(tool, **overrides)


def make_discovered(
    source: Path,
    *,
    name: str | None = None,
    language: Language = Language.PYTHON,
    entrypoint: str | None = "main.py",
    category_hint: str | None = None,
    is_binary: bool = False,
    digest: ContentHash | None = None,
    manifest: ToolManifest | None = None,
) -> DiscoveredTool:
    return DiscoveredTool(
        source_path=source,
        root_path=source,
        name=name or source.name,
        language=language,
        entrypoint=PurePath(entrypoint) if entrypoint is not None else None,
        category_hint=category_hint,
        is_binary=is_binary,
        content_hash=digest,
        manifest=manifest,
    )

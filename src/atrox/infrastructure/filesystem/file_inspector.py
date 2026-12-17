from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path, PurePath

from atrox.domain.entities import DiscoveredTool, PathSkipped, ScanEvent, ScanOptions, ToolDiscovered
from atrox.domain.ports import FileHasher
from atrox.domain.value_objects import Language
from atrox.infrastructure.filesystem.language_detector import LanguageDetector
from atrox.infrastructure.filesystem.project_layout import category_hint, is_tool_language
from atrox.infrastructure.filesystem.skip_reasons import unhashable_reason


class StandaloneFileInspector:
    def __init__(self, hasher: FileHasher, detector: LanguageDetector) -> None:
        self._hasher = hasher
        self._detector = detector

    def inspect(self, path: Path, size_bytes: int, root: Path, options: ScanOptions) -> Iterator[ScanEvent]:
        content_path = path.resolve() if options.follow_symlinks else path
        language = self._detector.detect(content_path)
        if not is_tool_language(language):
            return
        content_hash = self._hasher.hash_file(content_path, options.max_hash_bytes)
        if content_hash is None:
            yield PathSkipped(path, unhashable_reason(content_path, options.max_hash_bytes))
            return
        yield ToolDiscovered(
            DiscoveredTool(
                source_path=path,
                root_path=path.parent,
                name=path.name,
                language=language,
                entrypoint=PurePath(path.name),
                category_hint=category_hint(root, path),
                is_binary=language is Language.BINARY,
                content_hash=content_hash,
                size_bytes=size_bytes,
                files_count=1,
            )
        )

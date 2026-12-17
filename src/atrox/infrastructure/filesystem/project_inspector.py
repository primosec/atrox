from __future__ import annotations

import os
import stat
from collections.abc import Generator, Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from atrox.domain.entities import (
    MANIFEST_FILE_NAME,
    DiscoveredTool,
    PathSkipped,
    ScanEvent,
    ScanOptions,
    SkipReason,
    ToolDiscovered,
    ToolManifest,
)
from atrox.domain.errors import PathOutsideRootError
from atrox.domain.ports import CancellationToken, FileHasher
from atrox.domain.services import ensure_within
from atrox.domain.value_objects import ContentHash, Language
from atrox.infrastructure.filesystem.language_detector import LanguageDetector
from atrox.infrastructure.filesystem.manifest_reader import ManifestReader
from atrox.infrastructure.filesystem.project_layout import ENTRYPOINT_CANDIDATES, category_hint, is_tool_language
from atrox.infrastructure.filesystem.project_survey import ProjectSurvey, ProjectSurveyor
from atrox.infrastructure.filesystem.skip_reasons import unhashable_reason


@dataclass(frozen=True, slots=True)
class _Entrypoint:
    relative: PurePosixPath
    content_hash: ContentHash


class ProjectInspector:
    def __init__(
        self,
        hasher: FileHasher,
        detector: LanguageDetector,
        manifest_reader: ManifestReader,
        surveyor: ProjectSurveyor,
    ) -> None:
        self._hasher = hasher
        self._detector = detector
        self._manifest_reader = manifest_reader
        self._surveyor = surveyor

    def inspect(
        self,
        directory: Path,
        names: frozenset[str],
        root: Path,
        options: ScanOptions,
        cancel: CancellationToken,
    ) -> Iterator[ScanEvent]:
        manifest = yield from self._read_manifest(directory, names)
        survey = self._surveyor.survey(directory, options, cancel)
        entrypoint = yield from self._hashed_entrypoint(directory, manifest, options)
        entrypoint_language = self._entrypoint_language(directory, entrypoint)
        yield ToolDiscovered(
            DiscoveredTool(
                source_path=directory,
                root_path=directory,
                name=directory.name,
                language=_project_language(entrypoint_language, manifest, survey),
                entrypoint=entrypoint.relative if entrypoint else None,
                category_hint=category_hint(root, directory),
                is_binary=entrypoint_language is Language.BINARY,
                content_hash=entrypoint.content_hash if entrypoint else None,
                manifest=manifest,
                size_bytes=survey.size_bytes,
                files_count=survey.files_count,
            )
        )

    def _read_manifest(self, directory: Path, names: frozenset[str]) -> Generator[ScanEvent, None, ToolManifest | None]:
        if MANIFEST_FILE_NAME not in names:
            return None
        manifest_path = directory / MANIFEST_FILE_NAME
        manifest = self._manifest_reader.read(manifest_path)
        if manifest is None:
            yield PathSkipped(manifest_path, SkipReason.INVALID_MANIFEST)
        return manifest

    def _hashed_entrypoint(
        self, directory: Path, manifest: ToolManifest | None, options: ScanOptions
    ) -> Generator[ScanEvent, None, _Entrypoint | None]:
        relative = _select_entrypoint(directory, manifest)
        if relative is None:
            return None
        entry_path = directory / relative
        content_hash = self._hasher.hash_file(entry_path, options.max_hash_bytes)
        if content_hash is None:
            yield PathSkipped(entry_path, unhashable_reason(entry_path, options.max_hash_bytes))
            return None
        return _Entrypoint(relative, content_hash)

    def _entrypoint_language(self, directory: Path, entrypoint: _Entrypoint | None) -> Language:
        if entrypoint is None:
            return Language.UNKNOWN
        return self._detector.detect(directory / entrypoint.relative)


def _project_language(entrypoint_language: Language, manifest: ToolManifest | None, survey: ProjectSurvey) -> Language:
    if is_tool_language(entrypoint_language):
        return entrypoint_language
    declared = _declared_language(manifest)
    if declared is not None:
        return declared
    return survey.dominant_language


def _select_entrypoint(directory: Path, manifest: ToolManifest | None) -> PurePosixPath | None:
    declared = (manifest.entrypoint,) if manifest and manifest.entrypoint else ()
    for candidate in (*declared, *ENTRYPOINT_CANDIDATES):
        if _is_regular_file_within(directory, candidate):
            return PurePosixPath(candidate)
    return None


def _declared_language(manifest: ToolManifest | None) -> Language | None:
    if manifest is None or not manifest.language:
        return None
    try:
        language = Language(manifest.language.strip().lower())
    except ValueError:
        return None
    return language if is_tool_language(language) else None


def _is_regular_file_within(directory: Path, relative: str) -> bool:
    candidate = directory / relative
    try:
        ensure_within(candidate, directory)
        return stat.S_ISREG(os.lstat(candidate).st_mode)
    except (OSError, PathOutsideRootError):
        return False

from __future__ import annotations

import itertools
import os
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from atrox.domain.entities import ScanOptions
from atrox.domain.ports import CancellationToken
from atrox.domain.value_objects import Language
from atrox.infrastructure.filesystem.language_detector import LanguageDetector
from atrox.infrastructure.filesystem.project_layout import is_tool_language

MAX_SURVEY_ENTRIES = 2_000


@dataclass(slots=True)
class ProjectSurvey:
    files_count: int = 0
    size_bytes: int = 0
    languages: Counter[Language] = field(default_factory=Counter)

    @property
    def dominant_language(self) -> Language:
        if not self.languages:
            return Language.UNKNOWN
        ranked = sorted(self.languages.items(), key=lambda item: (-item[1], item[0].value))
        return ranked[0][0]


class ProjectSurveyor:
    def __init__(self, detector: LanguageDetector, max_entries: int = MAX_SURVEY_ENTRIES) -> None:
        self._detector = detector
        self._max_entries = max_entries

    def survey(self, directory: Path, options: ScanOptions, cancel: CancellationToken) -> ProjectSurvey:
        result = ProjectSurvey()
        pending = [directory]
        budget = self._max_entries
        while pending and budget > 0 and not cancel.cancelled:
            entries = self._list(pending.pop(), budget)
            budget -= len(entries)
            for entry in entries:
                self._account(entry, options, result, pending)
        return result

    def _account(
        self, entry: os.DirEntry[str], options: ScanOptions, result: ProjectSurvey, pending: list[Path]
    ) -> None:
        if entry.name in options.ignored_names or entry.name.startswith("."):
            return
        try:
            if entry.is_symlink():
                return
            if entry.is_dir(follow_symlinks=False):
                pending.append(Path(entry.path))
                return
            if not entry.is_file(follow_symlinks=False):
                return
            result.size_bytes += entry.stat(follow_symlinks=False).st_size
        except OSError:
            return
        result.files_count += 1
        language = self._detector.from_name(entry.name)
        if language is not None and is_tool_language(language):
            result.languages[language] += 1

    @staticmethod
    def _list(directory: Path, limit: int) -> list[os.DirEntry[str]]:
        try:
            with os.scandir(directory) as iterator:
                return sorted(itertools.islice(iterator, limit), key=lambda entry: entry.name)
        except OSError:
            return []

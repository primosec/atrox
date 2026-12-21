from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from metadata_extractor.application.contracts import DirectoryEntry, EntryKind, FileSystem
from metadata_extractor.domain.errors import InvalidTargetError
from metadata_extractor.domain.file_types import extension_of
from metadata_extractor.domain.report import (
    ExtractionPlan,
    PlanLimits,
    PlannedAction,
    PlannedFile,
    SkippedEntry,
    SkipReason,
    TargetKind,
)
from metadata_extractor.domain.text import printable

MAX_SKIPPED_EXAMPLES = 50
MAX_DISPLAY_LENGTH = 240


@dataclass(slots=True)
class _Walk:
    root: Path
    limits: PlanLimits
    files: list[PlannedFile] = field(default_factory=list)
    skipped: list[SkippedEntry] = field(default_factory=list)
    counts: Counter[SkipReason] = field(default_factory=Counter)
    seen: int = 0

    @property
    def exhausted(self) -> bool:
        return self.seen >= self.limits.max_entries

    def skip(self, path: Path, reason: SkipReason) -> None:
        self.counts[reason] += 1
        if len(self.skipped) < MAX_SKIPPED_EXAMPLES:
            self.skipped.append(SkippedEntry(self.display(path), reason))

    def add(self, entry: DirectoryEntry) -> None:
        if len(self.files) >= self.limits.max_files:
            self.skip(entry.path, SkipReason.FILE_LIMIT)
            return
        self.files.append(planned_file(entry, self.display(entry.path), self.limits))

    def display(self, path: Path) -> str:
        relative = path.relative_to(self.root).as_posix() if path != self.root else path.name
        return printable(relative, MAX_DISPLAY_LENGTH)


def build_plan(
    files: FileSystem, target: Path, limits: PlanLimits, expected: TargetKind | None = None
) -> ExtractionPlan:
    entry = files.inspect(target)
    kind = _target_kind(entry)
    if expected is not None and kind is not expected:
        raise InvalidTargetError(f"Era esperado um(a) {expected.label}, mas {_shown(target)} é um(a) {kind.label}")
    display = printable(str(target), MAX_DISPLAY_LENGTH)
    if kind is TargetKind.FILE:
        planned = planned_file(entry, printable(target.name, MAX_DISPLAY_LENGTH), limits)
        return ExtractionPlan(target, display, kind, limits, files=(planned,))
    walk = _Walk(target, limits)
    _visit(files, walk, target, depth=0)
    return ExtractionPlan(target, display, kind, limits, tuple(walk.files), tuple(walk.skipped), dict(walk.counts))


def planned_file(entry: DirectoryEntry, display: str, limits: PlanLimits) -> PlannedFile:
    action = PlannedAction.READ if entry.size <= limits.max_size_bytes else PlannedAction.TOO_LARGE
    return PlannedFile(entry.path, display, entry.size, extension_of(entry.name), action)


def _visit(files: FileSystem, walk: _Walk, directory: Path, depth: int) -> None:
    try:
        listing = files.list_directory(directory, walk.limits.max_entries - walk.seen)
    except OSError:
        walk.skip(directory, SkipReason.UNREADABLE_DIRECTORY)
        return
    entries = sorted(listing.entries, key=lambda item: item.name)
    walk.seen += len(entries)
    subdirectories: list[DirectoryEntry] = []
    for entry in entries:
        if entry.kind is EntryKind.FILE:
            walk.add(entry)
        elif entry.kind is EntryKind.DIRECTORY:
            subdirectories.append(entry)
        elif entry.kind is EntryKind.SYMLINK:
            walk.skip(entry.path, SkipReason.SYMLINK)
        elif entry.kind is EntryKind.SPECIAL:
            walk.skip(entry.path, SkipReason.SPECIAL)
    if listing.truncated:
        walk.skip(directory, SkipReason.ENTRY_LIMIT)
    for subdirectory in subdirectories:
        if depth + 1 > walk.limits.max_depth:
            walk.skip(subdirectory.path, SkipReason.DEPTH)
        elif walk.exhausted:
            walk.skip(subdirectory.path, SkipReason.ENTRY_LIMIT)
        else:
            _visit(files, walk, subdirectory.path, depth + 1)


def _target_kind(entry: DirectoryEntry) -> TargetKind:
    shown = _shown(entry.path)
    if entry.kind is EntryKind.MISSING:
        raise InvalidTargetError(f"{shown} não existe ou não pode ser acessado")
    if entry.kind is EntryKind.SYMLINK:
        raise InvalidTargetError(f"{shown} é um link simbólico; links nunca são seguidos, informe o caminho real")
    if entry.kind is EntryKind.SPECIAL:
        raise InvalidTargetError(f"{shown} não é um arquivo comum nem uma pasta")
    return TargetKind.FILE if entry.kind is EntryKind.FILE else TargetKind.DIRECTORY


def _shown(path: Path) -> str:
    return printable(str(path), MAX_DISPLAY_LENGTH)

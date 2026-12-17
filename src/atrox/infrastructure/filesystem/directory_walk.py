from __future__ import annotations

import os
import stat
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from atrox.domain.entities import PathSkipped, ScanEvent, ScanFailed, ScanOptions, ScanProgress, SkipReason
from atrox.domain.ports import CancellationToken
from atrox.infrastructure.filesystem.file_inspector import StandaloneFileInspector
from atrox.infrastructure.filesystem.project_inspector import ProjectInspector
from atrox.infrastructure.filesystem.project_layout import is_project_directory

PROGRESS_INTERVAL = 200
_WINDOWS_MOUNT_POINT_TAG = 0xA0000003


@dataclass(frozen=True, slots=True)
class _PendingDirectory:
    path: Path
    depth: int


class DirectoryWalk:
    def __init__(
        self,
        root: Path,
        options: ScanOptions,
        cancel: CancellationToken,
        files: StandaloneFileInspector,
        projects: ProjectInspector,
    ) -> None:
        self._root = root
        self._options = options
        self._cancel = cancel
        self._files = files
        self._projects = projects
        self._pending: list[_PendingDirectory] = []
        self._visited: set[tuple[int, int]] = set()
        self._directories_visited = 0
        self._files_seen = 0
        self._entries_seen = 0

    def events(self) -> Iterator[ScanEvent]:
        self._visited.add(_identity(self._root.stat()))
        self._pending.append(_PendingDirectory(self._root, 0))
        while self._pending and not self._cancel.cancelled:
            yield from self._visit(self._pending.pop())
        yield self._progress()

    def _visit(self, directory: _PendingDirectory) -> Iterator[ScanEvent]:
        try:
            entries = _sorted_entries(directory.path)
        except PermissionError:
            yield PathSkipped(directory.path, SkipReason.PERMISSION_DENIED)
            return
        except OSError as error:
            yield ScanFailed(directory.path, f"Falha ao ler o diretório: {error.strerror or error}")
            return
        self._directories_visited += 1
        names = frozenset(entry.name for entry in entries)
        if is_project_directory(names, is_scan_root=directory.path == self._root):
            yield from self._projects.inspect(directory.path, names, self._root, self._options, self._cancel)
            return
        children: list[_PendingDirectory] = []
        for entry in entries:
            if self._cancel.cancelled:
                return
            yield from self._visit_entry(entry, directory.depth, children)
            yield from self._periodic_progress()
        self._pending.extend(reversed(children))

    def _visit_entry(
        self, entry: os.DirEntry[str], depth: int, children: list[_PendingDirectory]
    ) -> Iterator[ScanEvent]:
        self._entries_seen += 1
        path = Path(entry.path)
        if entry.name in self._options.ignored_names:
            yield PathSkipped(path, SkipReason.IGNORED)
            return
        if entry.name.startswith("."):
            return
        try:
            yield from self._classify(entry, path, depth, children)
        except PermissionError:
            yield PathSkipped(path, SkipReason.PERMISSION_DENIED)
        except FileNotFoundError:
            yield PathSkipped(path, SkipReason.NOT_REGULAR)
        except OSError as error:
            yield ScanFailed(path, f"Falha ao inspecionar o caminho: {error.strerror or error}")

    def _classify(
        self, entry: os.DirEntry[str], path: Path, depth: int, children: list[_PendingDirectory]
    ) -> Iterator[ScanEvent]:
        if _is_link(entry) and not self._options.follow_symlinks:
            yield PathSkipped(path, SkipReason.SYMLINK)
            return
        info = path.stat(follow_symlinks=self._options.follow_symlinks)
        if stat.S_ISDIR(info.st_mode):
            yield from self._enqueue_directory(path, info, depth + 1, children)
        elif stat.S_ISREG(info.st_mode):
            self._files_seen += 1
            yield from self._files.inspect(path, info.st_size, self._root, self._options)
        else:
            yield PathSkipped(path, SkipReason.NOT_REGULAR)

    def _enqueue_directory(
        self, path: Path, info: os.stat_result, depth: int, children: list[_PendingDirectory]
    ) -> Iterator[ScanEvent]:
        if depth > self._options.max_depth:
            yield PathSkipped(path, SkipReason.DEPTH_LIMIT)
            return
        identity = _identity(info)
        if identity in self._visited:
            yield PathSkipped(path, SkipReason.CYCLE)
            return
        self._visited.add(identity)
        children.append(_PendingDirectory(path, depth))

    def _periodic_progress(self) -> Iterator[ScanEvent]:
        if self._entries_seen % PROGRESS_INTERVAL == 0:
            yield self._progress()

    def _progress(self) -> ScanProgress:
        return ScanProgress(directories_visited=self._directories_visited, files_seen=self._files_seen)


def _sorted_entries(directory: Path) -> list[os.DirEntry[str]]:
    with os.scandir(directory) as iterator:
        return sorted(iterator, key=lambda entry: entry.name)


def _identity(info: os.stat_result) -> tuple[int, int]:
    return info.st_dev, info.st_ino


def _is_link(entry: os.DirEntry[str]) -> bool:
    if entry.is_symlink():
        return True
    reparse_tag: int = getattr(entry.stat(follow_symlinks=False), "st_reparse_tag", 0)
    return reparse_tag == _WINDOWS_MOUNT_POINT_TAG

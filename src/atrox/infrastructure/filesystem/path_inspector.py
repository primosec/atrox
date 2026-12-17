from __future__ import annotations

import stat
from collections.abc import Callable
from pathlib import Path


class LocalPathInspector:
    def is_file(self, path: Path) -> bool:
        return _mode_matches(path, stat.S_ISREG)

    def is_directory(self, path: Path) -> bool:
        return _mode_matches(path, stat.S_ISDIR)


def _mode_matches(path: Path, predicate: Callable[[int], bool]) -> bool:
    try:
        mode = path.stat().st_mode
    except (OSError, ValueError):
        return False
    return predicate(mode)

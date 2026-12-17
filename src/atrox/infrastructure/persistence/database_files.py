from __future__ import annotations

from pathlib import Path

COMPANION_SUFFIXES: tuple[str, ...] = ("-wal", "-shm", "-journal")


def companion_files(path: Path) -> tuple[Path, ...]:
    return tuple(path.with_name(path.name + suffix) for suffix in COMPANION_SUFFIXES)


def remove_companion_files(path: Path) -> None:
    for companion in companion_files(path):
        companion.unlink(missing_ok=True)


def remove_database_files(path: Path) -> None:
    remove_companion_files(path)
    path.unlink(missing_ok=True)


def database_size_bytes(path: Path) -> int:
    candidates = (path, path.with_name(path.name + "-wal"))
    return sum(candidate.stat().st_size for candidate in candidates if candidate.is_file())

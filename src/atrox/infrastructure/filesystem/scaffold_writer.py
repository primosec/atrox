from __future__ import annotations

import contextlib
import os
import stat
from collections.abc import Sequence
from pathlib import Path

from atrox.domain.entities import ScaffoldFile
from atrox.domain.errors import DuplicateEntityError, ScaffoldError
from atrox.infrastructure.filesystem.safe_file import write_new_file

DIRECTORY_MODE = 0o755
FILE_MODE = 0o644
HIDDEN_PREFIX = "."


class FileToolScaffoldWriter:
    def category_folders(self, root: Path) -> tuple[str, ...]:
        return tuple(sorted(entry.name for entry in _visible_directories(root)))

    def occupied(self, root: Path, folder_name: str) -> tuple[Path, ...]:
        candidates = (Path(entry.path) / folder_name for entry in _visible_directories(root))
        return tuple(sorted(candidate for candidate in candidates if _path_exists(candidate)))

    def write(self, root: Path, category_folder: str, folder_name: str, files: Sequence[ScaffoldFile]) -> Path:
        created: list[Path] = []
        tool_directory = root / category_folder / folder_name
        try:
            category_directory = self._category_directory(root / category_folder, created)
            _make_directory(category_directory / folder_name, created)
            for file in files:
                target = tool_directory.joinpath(*file.path.parts)
                self._ensure_parents(tool_directory, target.parent, created)
                write_new_file(target, file.content.encode("utf-8"), FILE_MODE)
                created.append(target)
        except FileExistsError as error:
            _roll_back(created)
            raise DuplicateEntityError("Pasta da ferramenta", tool_directory) from error
        except OSError as error:
            _roll_back(created)
            reason = error.strerror or type(error).__name__
            raise ScaffoldError(f"Não foi possível criar {error.filename or tool_directory}: {reason}") from error
        except BaseException:
            _roll_back(created)
            raise
        return tool_directory

    def _category_directory(self, path: Path, created: list[Path]) -> Path:
        try:
            status = path.lstat()
        except FileNotFoundError:
            _make_directory(path, created)
            return path
        if not stat.S_ISDIR(status.st_mode):
            raise ScaffoldError(f"A pasta de categoria não é um diretório comum: {path}")
        return path

    def _ensure_parents(self, tool_directory: Path, parent: Path, created: list[Path]) -> None:
        current = tool_directory
        for part in parent.relative_to(tool_directory).parts:
            current = current / part
            if current not in created:
                _make_directory(current, created)


def _visible_directories(root: Path) -> list[os.DirEntry[str]]:
    try:
        with os.scandir(root) as entries:
            return [
                entry
                for entry in entries
                if not entry.name.startswith(HIDDEN_PREFIX) and entry.is_dir(follow_symlinks=False)
            ]
    except OSError as error:
        raise ScaffoldError(f"Não foi possível ler a pasta raiz {root}: {error.strerror}") from error


def _path_exists(path: Path) -> bool:
    return path.is_symlink() or path.exists()


def _make_directory(path: Path, created: list[Path]) -> None:
    path.mkdir(mode=DIRECTORY_MODE)
    created.append(path)


def _roll_back(created: list[Path]) -> None:
    for path in reversed(created):
        with contextlib.suppress(OSError):
            if path.is_dir() and not path.is_symlink():
                path.rmdir()
            else:
                path.unlink()

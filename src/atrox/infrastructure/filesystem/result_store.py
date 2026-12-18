from __future__ import annotations

import contextlib
import os
import secrets
import stat
from pathlib import Path

from atrox.domain.ports import Clock
from atrox.infrastructure.filesystem.execution_log_store import sanitize_log_name
from atrox.infrastructure.filesystem.safe_file import open_regular_file
from atrox.infrastructure.platform.files import create_private_file, ensure_private_directory

RESULT_SUFFIX = ".json"
TOKEN_BYTES = 8
MAX_NAME_ATTEMPTS = 16
STALE_AFTER_SECONDS = 2 * 86_400


class FileResultStore:
    def __init__(self, directory: Path, clock: Clock) -> None:
        self._directory = directory
        self._clock = clock

    def prepare(self, name: str) -> Path:
        directory = ensure_private_directory(self._directory).resolve()
        self._purge_stale(directory)
        stem = sanitize_log_name(name)
        for _ in range(MAX_NAME_ATTEMPTS):
            try:
                return create_private_file(directory / f"{stem}-{secrets.token_hex(TOKEN_BYTES)}{RESULT_SUFFIX}")
            except FileExistsError:
                continue
        raise FileExistsError(f"Não foi possível criar um arquivo de resultado exclusivo para {name}")

    def collect(self, path: Path, max_bytes: int) -> bytes | None:
        if path.parent.resolve() != self._directory.resolve():
            return None
        try:
            with open_regular_file(path) as opened:
                return opened.read_at_most(max(0, max_bytes))
        except OSError:
            return None
        finally:
            with contextlib.suppress(OSError):
                path.unlink()

    def _purge_stale(self, directory: Path) -> None:
        threshold = self._clock.now().timestamp() - STALE_AFTER_SECONDS
        with contextlib.suppress(OSError), os.scandir(directory) as entries:
            for entry in entries:
                details = entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(details.st_mode) or details.st_mtime >= threshold:
                    continue
                with contextlib.suppress(OSError):
                    Path(entry.path).unlink()

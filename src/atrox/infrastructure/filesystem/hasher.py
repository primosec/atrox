from __future__ import annotations

import hashlib
from pathlib import Path

from atrox.domain.value_objects import ContentHash
from atrox.infrastructure.filesystem.safe_file import open_regular_file


class Sha256FileHasher:
    def hash_file(self, path: Path, max_bytes: int) -> ContentHash | None:
        try:
            return self._hash_regular_file(path, max_bytes)
        except OSError:
            return None

    @staticmethod
    def _hash_regular_file(path: Path, max_bytes: int) -> ContentHash | None:
        with open_regular_file(path) as opened:
            if opened.size > max_bytes:
                return None
            digest = hashlib.sha256()
            total = 0
            for chunk in opened.chunks():
                total += len(chunk)
                if total > max_bytes:
                    return None
                digest.update(chunk)
        return ContentHash.sha256(digest.hexdigest())

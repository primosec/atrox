from __future__ import annotations

import os
from pathlib import Path

from atrox.domain.entities import SkipReason


def unhashable_reason(path: Path, max_bytes: int) -> SkipReason:
    try:
        size = os.lstat(path).st_size
    except PermissionError:
        return SkipReason.PERMISSION_DENIED
    except OSError:
        return SkipReason.NOT_REGULAR
    if size > max_bytes:
        return SkipReason.TOO_LARGE
    if not os.access(path, os.R_OK):
        return SkipReason.PERMISSION_DENIED
    return SkipReason.NOT_REGULAR

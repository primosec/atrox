from __future__ import annotations

import contextlib
from io import TextIOWrapper
from logging.handlers import RotatingFileHandler
from pathlib import Path

from atrox.infrastructure.platform.files import create_private_file, restrict_file


class PrivateRotatingFileHandler(RotatingFileHandler):
    def _open(self) -> TextIOWrapper:
        path = Path(self.baseFilename)
        with contextlib.suppress(FileExistsError):
            create_private_file(path)
        stream = super()._open()
        restrict_file(path)
        return stream

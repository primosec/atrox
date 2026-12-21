from __future__ import annotations

import struct
import zipfile
import zlib
from collections.abc import Callable

from metadata_extractor.domain.errors import MalformedContentError
from metadata_extractor.infrastructure.formats.collector import FieldCollector

MALFORMED_ERRORS: tuple[type[Exception], ...] = (
    MalformedContentError,
    struct.error,
    zlib.error,
    zipfile.BadZipFile,
    zipfile.LargeZipFile,
    ValueError,
    LookupError,
    EOFError,
    OverflowError,
    RecursionError,
    NotImplementedError,
    ZeroDivisionError,
)


def guarded(collector: FieldCollector, part: str, action: Callable[[], None]) -> None:
    try:
        action()
    except MALFORMED_ERRORS as error:
        collector.note(f"{part} ignorado: {_reason(error)}")


def _reason(error: Exception) -> str:
    if isinstance(error, MalformedContentError):
        return str(error)
    return "estrutura inválida ou corrompida"

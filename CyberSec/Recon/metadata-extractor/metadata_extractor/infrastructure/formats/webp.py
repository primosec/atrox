from __future__ import annotations

from functools import partial

from metadata_extractor.infrastructure.formats.collector import FieldCollector
from metadata_extractor.infrastructure.formats.exif import read_exif
from metadata_extractor.infrastructure.formats.guard import guarded
from metadata_extractor.infrastructure.formats.xmp import read_xmp

MAX_CHUNKS = 1_024
_HEADER = 12


def read_webp(content: bytes, collector: FieldCollector) -> None:
    for name, payload in _chunks(content, collector):
        if name == b"EXIF":
            guarded(collector, "Bloco EXIF", partial(_exif, payload, collector))
        elif name == b"XMP ":
            guarded(collector, "Bloco XMP", partial(read_xmp, payload, collector))


def _exif(payload: bytes, collector: FieldCollector) -> None:
    read_exif(payload, collector)


def _chunks(content: bytes, collector: FieldCollector) -> list[tuple[bytes, bytes]]:
    found: list[tuple[bytes, bytes]] = []
    position = _HEADER
    while position + 8 <= len(content) and len(found) < MAX_CHUNKS:
        name = content[position : position + 4]
        size = int.from_bytes(content[position + 4 : position + 8], "little")
        if position + 8 + size > len(content):
            collector.note("Bloco WebP truncado")
            break
        found.append((name, content[position + 8 : position + 8 + size]))
        position += 8 + size + (size & 1)
    return found

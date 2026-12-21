from __future__ import annotations

from functools import partial

from metadata_extractor.infrastructure.formats.collector import FieldCollector
from metadata_extractor.infrastructure.formats.exif import read_exif
from metadata_extractor.infrastructure.formats.guard import guarded
from metadata_extractor.infrastructure.formats.xmp import read_xmp


def read_tiff(content: bytes, collector: FieldCollector) -> None:
    packets: list[bytes] = []

    def exif() -> None:
        xmp = read_exif(content, collector, "TIFF")
        if xmp is not None:
            packets.append(xmp)

    guarded(collector, "Estrutura TIFF", exif)
    for packet in packets:
        guarded(collector, "Bloco XMP", partial(read_xmp, packet, collector))

from __future__ import annotations

from metadata_extractor.domain.fields import FieldKind
from metadata_extractor.infrastructure.formats.collector import FieldCollector
from metadata_extractor.infrastructure.formats.exif import EXIF_PREFIX, read_exif
from metadata_extractor.infrastructure.formats.guard import guarded
from metadata_extractor.infrastructure.formats.xmp import read_xmp

MAX_SEGMENTS = 512
XMP_PREFIX = b"http://ns.adobe.com/xap/1.0/\x00"
EXTENDED_XMP_PREFIX = b"http://ns.adobe.com/xmp/extension/\x00"
PHOTOSHOP_PREFIX = b"Photoshop 3.0\x00"
_APP1 = 0xE1
_APP13 = 0xED
_COMMENT = 0xFE
_START_OF_SCAN = 0xDA
_END_OF_IMAGE = 0xD9
_STANDALONE = frozenset({0x01, *range(0xD0, 0xD8)})


def read_jpeg(content: bytes, collector: FieldCollector) -> None:
    for marker, payload in _segments(content, collector):
        _read_segment(marker, payload, collector)


def _segments(content: bytes, collector: FieldCollector) -> list[tuple[int, bytes]]:
    found: list[tuple[int, bytes]] = []
    position = 2
    while position + 4 <= len(content) and len(found) < MAX_SEGMENTS:
        if content[position] != 0xFF:
            collector.note("Estrutura JPEG interrompida antes da imagem")
            break
        marker = content[position + 1]
        if marker == 0xFF:
            position += 1
            continue
        if marker in _STANDALONE:
            position += 2
            continue
        if marker in {_START_OF_SCAN, _END_OF_IMAGE}:
            break
        length = int.from_bytes(content[position + 2 : position + 4], "big")
        if length < 2 or position + 2 + length > len(content):
            collector.note("Segmento JPEG truncado")
            break
        found.append((marker, content[position + 4 : position + 2 + length]))
        position += 2 + length
    return found


def _read_segment(marker: int, payload: bytes, collector: FieldCollector) -> None:
    if marker == _APP1 and payload.startswith(EXIF_PREFIX):
        guarded(collector, "Bloco EXIF", lambda: _exif(payload, collector))
    elif marker == _APP1 and payload.startswith(XMP_PREFIX):
        guarded(collector, "Bloco XMP", lambda: read_xmp(payload[len(XMP_PREFIX) :], collector))
    elif marker == _APP1 and payload.startswith(EXTENDED_XMP_PREFIX):
        collector.note("XMP estendido presente e não decodificado nesta versão")
    elif marker == _APP13 and payload.startswith(PHOTOSHOP_PREFIX):
        collector.note("Bloco Photoshop/IPTC presente e não decodificado nesta versão (pode conter autor e local)")
    elif marker == _COMMENT:
        collector.add(FieldKind.COMMENT, "Comentário JPEG", payload, "JPEG COM")


def _exif(payload: bytes, collector: FieldCollector) -> None:
    xmp = read_exif(payload, collector)
    if xmp is not None:
        read_xmp(xmp, collector)

from __future__ import annotations

from functools import partial

from metadata_extractor.domain.fields import FieldKind
from metadata_extractor.infrastructure.formats.collector import FieldCollector
from metadata_extractor.infrastructure.formats.compression import inflate
from metadata_extractor.infrastructure.formats.exif import read_exif
from metadata_extractor.infrastructure.formats.guard import guarded
from metadata_extractor.infrastructure.formats.xmp import read_xmp

MAX_CHUNKS = 4_096
MAX_TEXT_CHUNKS = 128
SIGNATURE_LENGTH = 8
XMP_KEYWORD = "XML:com.adobe.xmp"
RAW_EXIF_KEYWORDS = frozenset({"Raw profile type exif", "Raw profile type APP1"})
TEXT_KEYWORDS: dict[str, tuple[FieldKind, str]] = {
    "author": (FieldKind.PERSON, "Autor"),
    "software": (FieldKind.SOFTWARE, "Software"),
    "creation time": (FieldKind.DATE, "Criado em"),
    "comment": (FieldKind.COMMENT, "Comentário"),
    "description": (FieldKind.DESCRIPTION, "Descrição"),
    "title": (FieldKind.DESCRIPTION, "Título"),
    "copyright": (FieldKind.PERSON, "Direitos autorais"),
    "source": (FieldKind.DEVICE, "Equipamento de origem"),
    "disclaimer": (FieldKind.OTHER, "Aviso legal"),
    "warning": (FieldKind.OTHER, "Aviso"),
}


def read_png(content: bytes, collector: FieldCollector) -> None:
    texts = 0
    for name, payload in _chunks(content, collector):
        if name in {b"tEXt", b"zTXt", b"iTXt"}:
            texts += 1
            if texts > MAX_TEXT_CHUNKS:
                collector.note(f"Mais de {MAX_TEXT_CHUNKS} blocos de texto PNG; os demais foram ignorados")
                return
            guarded(collector, "Bloco de texto PNG", partial(_text, name, payload, collector))
        elif name == b"eXIf":
            guarded(collector, "Bloco EXIF", partial(_exif, payload, collector))
        elif name == b"tIME" and len(payload) == 7:
            _time(payload, collector)


def _chunks(content: bytes, collector: FieldCollector) -> list[tuple[bytes, bytes]]:
    found: list[tuple[bytes, bytes]] = []
    position = SIGNATURE_LENGTH
    while len(found) < MAX_CHUNKS:
        if position + 12 > len(content):
            collector.note("Bloco PNG truncado antes do fim da imagem")
            break
        size = int.from_bytes(content[position : position + 4], "big")
        name = content[position + 4 : position + 8]
        if position + 12 + size > len(content):
            collector.note("Bloco PNG truncado")
            break
        found.append((name, content[position + 8 : position + 8 + size]))
        if name == b"IEND":
            break
        position += 12 + size
    return found


def _text(name: bytes, payload: bytes, collector: FieldCollector) -> None:
    raw_keyword, _, rest = payload.partition(b"\x00")
    keyword = raw_keyword.decode("latin-1")
    if name == b"tEXt":
        text = rest.decode("latin-1")
    elif name == b"zTXt":
        text = inflate(rest[1:]).decode("latin-1")
    else:
        text = _international(rest)
    if keyword == XMP_KEYWORD:
        read_xmp(text.encode("utf-8"), collector, "XMP (PNG)")
    elif keyword in RAW_EXIF_KEYWORDS:
        read_exif(_raw_profile(text), collector, "EXIF (PNG)")
    else:
        kind, label = TEXT_KEYWORDS.get(keyword.lower(), (FieldKind.OTHER, f"Texto PNG: {keyword}"))
        collector.add(kind, label, text, f"PNG {name.decode('ascii')}")


def _international(rest: bytes) -> str:
    compressed, _method = rest[0], rest[1]
    _language, _, after_language = rest[2:].partition(b"\x00")
    _translated, _, text = after_language.partition(b"\x00")
    return (inflate(text) if compressed else text).decode("utf-8", errors="replace")


def _raw_profile(text: str) -> bytes:
    lines = text.strip().splitlines()
    return bytes.fromhex("".join(lines[2:]))


def _exif(payload: bytes, collector: FieldCollector) -> None:
    read_exif(payload, collector, "EXIF (PNG)")


def _time(payload: bytes, collector: FieldCollector) -> None:
    year = int.from_bytes(payload[:2], "big")
    month, day, hour, minute, second = payload[2:7]
    collector.add(
        FieldKind.DATE,
        "Modificado em (PNG)",
        f"{year:04d}-{month:02d}-{day:02d} {hour:02d}:{minute:02d}:{second:02d}",
        "PNG tIME",
    )

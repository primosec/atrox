from __future__ import annotations

import struct
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction

from metadata_extractor.domain.errors import MalformedContentError
from metadata_extractor.domain.fields import FieldKind
from metadata_extractor.infrastructure.formats.collector import FieldCollector

MAX_ENTRIES_PER_IFD = 1_000
MAX_IFDS = 16
MAX_VALUE_BYTES = 64 * 1_024
EXIF_PREFIX = b"Exif\x00\x00"
EXIF_IFD_TAG = 0x8769
GPS_IFD_TAG = 0x8825
XMP_TAG = 0x02BC
_TYPE_SIZES = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8, 13: 4}
_ASCII = 2
_SHORT = 3
_LONG = 4
_RATIONAL = 5
_SRATIONAL = 10
_IFD = 13
_SIGNED_FORMATS = {6: "b", 8: "h", 9: "i"}
_UNSIGNED_FORMATS = {1: "B", 3: "H", 4: "I", 7: "B"}
_CHARSET_PREFIX = 8
_WINDOWS_XP_TAGS = frozenset({0x9C9B, 0x9C9C, 0x9C9D, 0x9C9E, 0x9C9F})

FieldSpec = tuple[FieldKind, str]
TEXT_TAGS: dict[int, FieldSpec] = {
    0x010E: (FieldKind.DESCRIPTION, "Descrição da imagem"),
    0x010F: (FieldKind.DEVICE, "Marca"),
    0x0110: (FieldKind.DEVICE, "Modelo"),
    0x0131: (FieldKind.SOFTWARE, "Software"),
    0x0132: (FieldKind.DATE, "Modificado em"),
    0x013B: (FieldKind.PERSON, "Autor (Artist)"),
    0x013C: (FieldKind.MACHINE, "Computador (HostComputer)"),
    0x8298: (FieldKind.PERSON, "Direitos autorais"),
    0x9C9B: (FieldKind.DESCRIPTION, "Título (Windows)"),
    0x9C9C: (FieldKind.COMMENT, "Comentário (Windows)"),
    0x9C9D: (FieldKind.PERSON, "Autor (Windows)"),
    0x9C9E: (FieldKind.DESCRIPTION, "Palavras-chave (Windows)"),
    0x9C9F: (FieldKind.DESCRIPTION, "Assunto (Windows)"),
    0x9003: (FieldKind.DATE, "Capturado em"),
    0x9004: (FieldKind.DATE, "Digitalizado em"),
    0x9011: (FieldKind.DATE, "Fuso horário da captura"),
    0x9286: (FieldKind.COMMENT, "Comentário do usuário"),
    0xA420: (FieldKind.IDENTIFIER, "Identificador único da imagem"),
    0xA430: (FieldKind.PERSON, "Dono da câmera"),
    0xA431: (FieldKind.SERIAL, "Número de série do corpo"),
    0xA433: (FieldKind.DEVICE, "Marca da lente"),
    0xA434: (FieldKind.DEVICE, "Modelo da lente"),
    0xA435: (FieldKind.SERIAL, "Número de série da lente"),
}
DATE_TAGS = frozenset({0x0132, 0x9003, 0x9004})


@dataclass(frozen=True, slots=True)
class Entry:
    tag: int
    kind: int
    count: int
    raw: bytes


class TiffStructure:
    def __init__(self, data: bytes) -> None:
        if data[:4] == b"II*\x00":
            self.order = "<"
        elif data[:4] == b"MM\x00*":
            self.order = ">"
        else:
            raise MalformedContentError("cabeçalho TIFF inválido")
        self.data = data
        self._visited: set[int] = set()

    @property
    def first_ifd(self) -> int:
        return self.unpack("I", 4)[0]

    def unpack(self, code: str, offset: int) -> tuple[int, ...]:
        size = struct.calcsize(self.order + code)
        if offset < 0 or offset + size > len(self.data):
            raise MalformedContentError("deslocamento fora do bloco TIFF")
        return struct.unpack_from(self.order + code, self.data, offset)

    def entries(self, offset: int) -> dict[int, Entry]:
        if offset in self._visited or len(self._visited) >= MAX_IFDS:
            return {}
        self._visited.add(offset)
        count = self.unpack("H", offset)[0]
        if count > MAX_ENTRIES_PER_IFD:
            raise MalformedContentError("diretório TIFF com entradas demais")
        found: dict[int, Entry] = {}
        for index in range(count):
            entry = self._entry(offset + 2 + index * 12)
            if entry is not None:
                found.setdefault(entry.tag, entry)
        return found

    def _entry(self, position: int) -> Entry | None:
        tag, kind, count = self.unpack("HHI", position)
        size = _TYPE_SIZES.get(kind, 0) * count
        if size == 0 or size > MAX_VALUE_BYTES:
            return None
        start = position + 8 if size <= 4 else self.unpack("I", position + 8)[0]
        if start + size > len(self.data):
            return None
        return Entry(tag, kind, count, self.data[start : start + size])

    def integers(self, entry: Entry) -> tuple[int, ...]:
        code = _UNSIGNED_FORMATS.get(entry.kind) or _SIGNED_FORMATS.get(entry.kind)
        if code is None:
            return ()
        return struct.unpack(f"{self.order}{entry.count}{code}", entry.raw)

    def rationals(self, entry: Entry) -> tuple[Fraction, ...]:
        if entry.kind not in {_RATIONAL, _SRATIONAL}:
            return ()
        code = "I" if entry.kind == _RATIONAL else "i"
        numbers = struct.unpack(f"{self.order}{entry.count * 2}{code}", entry.raw)
        pairs = zip(numbers[::2], numbers[1::2], strict=True)
        return tuple(Fraction(top, bottom) for top, bottom in pairs if bottom)

    def text(self, entry: Entry) -> str:
        if entry.tag in _WINDOWS_XP_TAGS:
            return entry.raw.decode("utf-16-le", errors="replace").rstrip("\x00")
        if entry.tag == 0x9286:
            return _user_comment(entry.raw, self.order)
        if entry.kind not in {_ASCII, 1, 7}:
            return ""
        return _decode(entry.raw.split(b"\x00", 1)[0] if entry.kind == _ASCII else entry.raw.rstrip(b"\x00"))


def read_exif(data: bytes, collector: FieldCollector, source: str = "EXIF") -> bytes | None:
    payload = data[len(EXIF_PREFIX) :] if data.startswith(EXIF_PREFIX) else data
    tiff = TiffStructure(payload)
    main = tiff.entries(tiff.first_ifd)
    _add_text_fields(tiff, main, collector, source)
    for pointer, reader in ((EXIF_IFD_TAG, _add_text_fields), (GPS_IFD_TAG, _add_gps)):
        _follow(tiff, main.get(pointer), collector, source, reader)
    xmp = main.get(XMP_TAG)
    return xmp.raw if xmp is not None else None


SubReader = Callable[[TiffStructure, dict[int, Entry], FieldCollector, str], None]


def _follow(
    tiff: TiffStructure, pointer: Entry | None, collector: FieldCollector, source: str, reader: SubReader
) -> None:
    if pointer is None or pointer.kind not in {_LONG, _IFD}:
        return
    offsets = tiff.integers(Entry(pointer.tag, _LONG, 1, pointer.raw[:4]))
    if offsets:
        reader(tiff, tiff.entries(offsets[0]), collector, source)


def _add_text_fields(tiff: TiffStructure, entries: dict[int, Entry], collector: FieldCollector, source: str) -> None:
    for tag, entry in entries.items():
        spec = TEXT_TAGS.get(tag)
        if spec is None:
            continue
        value = tiff.text(entry)
        collector.add(spec[0], spec[1], _exif_date(value) if tag in DATE_TAGS else value, source)


def _add_gps(tiff: TiffStructure, entries: dict[int, Entry], collector: FieldCollector, source: str) -> None:
    latitude = _coordinate(tiff, entries, 2, 1, "S")
    longitude = _coordinate(tiff, entries, 4, 3, "W")
    if latitude is not None and longitude is not None:
        collector.add_position(latitude, longitude, f"{source} GPS", _altitude(tiff, entries))
    date = entries.get(0x1D)
    if date is not None:
        collector.add(FieldKind.DATE, "Data do GPS (UTC)", tiff.text(date).replace(":", "-"), f"{source} GPS")


def _coordinate(
    tiff: TiffStructure, entries: dict[int, Entry], value_tag: int, ref_tag: int, negative: str
) -> float | None:
    value, reference = entries.get(value_tag), entries.get(ref_tag)
    if value is None:
        return None
    parts = tiff.rationals(value)
    if len(parts) != 3:
        return None
    degrees = float(parts[0] + parts[1] / 60 + parts[2] / 3600)
    sign = -1 if reference is not None and tiff.text(reference).strip().upper() == negative else 1
    return sign * degrees


def _altitude(tiff: TiffStructure, entries: dict[int, Entry]) -> float | None:
    value = entries.get(6)
    if value is None:
        return None
    parts = tiff.rationals(value)
    if not parts:
        return None
    reference = entries.get(5)
    below = reference is not None and tiff.integers(reference)[:1] == (1,)
    return -float(parts[0]) if below else float(parts[0])


def _exif_date(value: str) -> str:
    date, _, time = value.partition(" ")
    if len(date) == 10 and date.count(":") == 2:
        return f"{date.replace(':', '-')} {time}".strip()
    return value


def _user_comment(raw: bytes, order: str) -> str:
    charset, body = raw[:_CHARSET_PREFIX], raw[_CHARSET_PREFIX:]
    if charset.startswith(b"UNICODE"):
        codec = "utf-16-le" if order == "<" else "utf-16-be"
        return body.decode(codec, errors="replace").strip("\x00 ")
    return _decode(body).strip("\x00 ")


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")

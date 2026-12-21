from __future__ import annotations

import math

from metadata_extractor.domain.fields import (
    MAX_LATITUDE,
    MAX_LONGITUDE,
    Extraction,
    FieldKind,
    GpsPosition,
    MetadataField,
)
from metadata_extractor.domain.file_types import FileType
from metadata_extractor.domain.text import collapse_spaces, printable

MAX_FIELDS = 100
MAX_NOTES = 20
MAX_POSITIONS = 5
MAX_LABEL_LENGTH = 80
MAX_NOTE_LENGTH = 240


class FieldCollector:
    def __init__(self) -> None:
        self._fields: list[MetadataField] = []
        self._keys: set[tuple[FieldKind, str, str]] = set()
        self._positions: list[GpsPosition] = []
        self._notes: list[str] = []
        self._dropped = 0
        self.refined_type: FileType | None = None

    def add(self, kind: FieldKind, label: str, value: object, source: str) -> None:
        text = _text_of(value)
        if not text:
            return
        shown = printable(text)
        key = (kind, label, shown)
        if key in self._keys:
            return
        if len(self._fields) >= MAX_FIELDS:
            self._dropped += 1
            return
        self._keys.add(key)
        self._fields.append(MetadataField(kind, printable(label, MAX_LABEL_LENGTH), shown, source))

    def add_position(self, latitude: float, longitude: float, source: str, altitude: float | None = None) -> None:
        if not _valid_coordinates(latitude, longitude):
            self.note(f"Coordenadas inválidas ignoradas ({source})")
            return
        if latitude == 0 and longitude == 0:
            self.note(f"Coordenadas GPS zeradas ignoradas, provável campo vazio ({source})")
            return
        position = GpsPosition(round(latitude, 6), round(longitude, 6), source, _rounded(altitude))
        if any(existing.label == position.label for existing in self._positions):
            return
        if len(self._positions) < MAX_POSITIONS:
            self._positions.append(position)
        self.add(FieldKind.GPS, "Coordenadas (latitude, longitude)", position.label, source)
        if position.altitude is not None:
            self.add(FieldKind.ALTITUDE, "Altitude (m)", f"{position.altitude:g}", source)

    def note(self, text: str) -> None:
        shown = printable(text, MAX_NOTE_LENGTH)
        if shown not in self._notes and len(self._notes) < MAX_NOTES:
            self._notes.append(shown)

    def result(self) -> Extraction:
        notes = list(self._notes)
        if self._dropped:
            notes.append(f"{self._dropped} campo(s) além do limite de {MAX_FIELDS} omitido(s)")
        return Extraction(tuple(self._fields), tuple(self._positions), tuple(notes), self.refined_type)


def _text_of(value: object) -> str:
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    return collapse_spaces(str(value).replace("\x00", " "))


def _valid_coordinates(latitude: float, longitude: float) -> bool:
    finite = math.isfinite(latitude) and math.isfinite(longitude)
    return finite and abs(latitude) <= MAX_LATITUDE and abs(longitude) <= MAX_LONGITUDE


def _rounded(altitude: float | None) -> float | None:
    if altitude is None or not math.isfinite(altitude):
        return None
    return round(altitude, 1)

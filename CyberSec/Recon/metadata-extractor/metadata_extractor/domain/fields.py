from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from metadata_extractor.domain.file_types import FileType

MAX_LATITUDE = 90.0
MAX_LONGITUDE = 180.0
COORDINATE_DIGITS = 6


class FieldCategory(StrEnum):
    PEOPLE = "people"
    SOFTWARE = "software"
    DATES = "dates"
    LOCATION = "location"
    DEVICE = "device"
    PATHS = "paths"
    ACCOUNTS = "accounts"
    COMMENTS = "comments"
    DOCUMENT = "document"
    OTHER = "other"

    @property
    def label(self) -> str:
        return _CATEGORY_LABELS[self]


_CATEGORY_LABELS: dict[FieldCategory, str] = {
    FieldCategory.PEOPLE: "Pessoas e organizações",
    FieldCategory.SOFTWARE: "Software e versões",
    FieldCategory.DATES: "Datas",
    FieldCategory.LOCATION: "Localização",
    FieldCategory.DEVICE: "Dispositivo",
    FieldCategory.PATHS: "Caminhos internos",
    FieldCategory.ACCOUNTS: "Usuários e máquinas",
    FieldCategory.COMMENTS: "Comentários, revisões e conteúdo oculto",
    FieldCategory.DOCUMENT: "Descrição do documento",
    FieldCategory.OTHER: "Outros",
}


class FieldKind(StrEnum):
    PERSON = "person"
    ORGANIZATION = "organization"
    SOFTWARE = "software"
    DATE = "date"
    GPS = "gps"
    ALTITUDE = "altitude"
    PLACE = "place"
    DEVICE = "device"
    SERIAL = "serial"
    PATH = "path"
    USER = "user"
    MACHINE = "machine"
    COMMENT = "comment"
    REVISION = "revision"
    HIDDEN = "hidden"
    EMBEDDED = "embedded"
    DESCRIPTION = "description"
    IDENTIFIER = "identifier"
    OTHER = "other"

    @property
    def category(self) -> FieldCategory:
        return _KIND_CATEGORIES[self]


_KIND_CATEGORIES: dict[FieldKind, FieldCategory] = {
    FieldKind.PERSON: FieldCategory.PEOPLE,
    FieldKind.ORGANIZATION: FieldCategory.PEOPLE,
    FieldKind.SOFTWARE: FieldCategory.SOFTWARE,
    FieldKind.DATE: FieldCategory.DATES,
    FieldKind.GPS: FieldCategory.LOCATION,
    FieldKind.ALTITUDE: FieldCategory.LOCATION,
    FieldKind.PLACE: FieldCategory.LOCATION,
    FieldKind.DEVICE: FieldCategory.DEVICE,
    FieldKind.SERIAL: FieldCategory.DEVICE,
    FieldKind.PATH: FieldCategory.PATHS,
    FieldKind.USER: FieldCategory.ACCOUNTS,
    FieldKind.MACHINE: FieldCategory.ACCOUNTS,
    FieldKind.COMMENT: FieldCategory.COMMENTS,
    FieldKind.REVISION: FieldCategory.COMMENTS,
    FieldKind.HIDDEN: FieldCategory.COMMENTS,
    FieldKind.EMBEDDED: FieldCategory.COMMENTS,
    FieldKind.DESCRIPTION: FieldCategory.DOCUMENT,
    FieldKind.IDENTIFIER: FieldCategory.DOCUMENT,
    FieldKind.OTHER: FieldCategory.OTHER,
}


@dataclass(frozen=True, slots=True)
class MetadataField:
    kind: FieldKind
    label: str
    value: str
    source: str

    @property
    def category(self) -> FieldCategory:
        return self.kind.category


@dataclass(frozen=True, slots=True)
class GpsPosition:
    latitude: float
    longitude: float
    source: str
    altitude: float | None = None

    def __post_init__(self) -> None:
        if not (abs(self.latitude) <= MAX_LATITUDE and abs(self.longitude) <= MAX_LONGITUDE):
            raise ValueError("coordenada fora da faixa válida")

    @property
    def label(self) -> str:
        return f"{self.latitude:.{COORDINATE_DIGITS}f}, {self.longitude:.{COORDINATE_DIGITS}f}"


@dataclass(frozen=True, slots=True)
class Extraction:
    fields: tuple[MetadataField, ...] = ()
    positions: tuple[GpsPosition, ...] = ()
    notes: tuple[str, ...] = ()
    refined_type: FileType | None = None

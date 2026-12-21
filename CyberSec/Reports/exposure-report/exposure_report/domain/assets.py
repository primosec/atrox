from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from enum import Enum

from exposure_report.domain.text import shorten

MAX_VALUE_LENGTH = 300
MAX_DETAIL_LENGTH = 300


class AssetKind(Enum):
    DOMAIN = "domain"
    ADDRESS = "address"
    SERVICE = "service"
    TECHNOLOGY = "technology"
    ASN = "asn"
    PREFIX = "prefix"
    URL = "url"
    DOCUMENT = "document"

    @property
    def label(self) -> str:
        return _LABELS[self]

    @property
    def short_label(self) -> str:
        return _SHORT_LABELS[self]


_LABELS = {
    AssetKind.DOMAIN: "Domínios e hosts",
    AssetKind.ADDRESS: "Endereços IP",
    AssetKind.SERVICE: "Portas e serviços",
    AssetKind.TECHNOLOGY: "Tecnologias",
    AssetKind.ASN: "Sistemas autônomos (ASN)",
    AssetKind.PREFIX: "Prefixos de rede",
    AssetKind.URL: "URLs de interesse",
    AssetKind.DOCUMENT: "Documentos e o que revelam",
}

_SHORT_LABELS = {
    AssetKind.DOMAIN: "domínios e hosts",
    AssetKind.ADDRESS: "IPs",
    AssetKind.SERVICE: "serviços",
    AssetKind.TECHNOLOGY: "tecnologias",
    AssetKind.ASN: "ASN",
    AssetKind.PREFIX: "prefixos",
    AssetKind.URL: "URLs",
    AssetKind.DOCUMENT: "documentos",
}

ORDERED_KINDS = tuple(AssetKind)


@dataclass(frozen=True, slots=True)
class Asset:
    kind: AssetKind
    value: str
    detail: str
    source: int

    @classmethod
    def of(cls, kind: AssetKind, value: str, detail: str, source: int) -> Asset:
        return cls(
            kind, shorten(normalize_value(kind, value), MAX_VALUE_LENGTH), shorten(detail, MAX_DETAIL_LENGTH), source
        )

    @property
    def key(self) -> tuple[AssetKind, str]:
        return self.kind, self.value.lower() if self.kind is not AssetKind.URL else self.value


def normalize_value(kind: AssetKind, value: str) -> str:
    cleaned = value.strip()
    if kind is AssetKind.DOMAIN:
        return cleaned.rstrip(".").lower()
    if kind is AssetKind.ADDRESS:
        return _address(cleaned)
    return cleaned


def _address(value: str) -> str:
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return value

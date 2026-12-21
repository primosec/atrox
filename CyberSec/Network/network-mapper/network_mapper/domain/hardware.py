from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

from network_mapper.domain.errors import VendorCatalogError

MAC_PATTERN = re.compile(r"[0-9a-f]{2}(?::[0-9a-f]{2}){5}")
PREFIX_PATTERN = re.compile(r"[0-9a-f]{2}(?::[0-9a-f]{2}){1,2}")
GROUP_BIT = 0x01
LOCAL_BIT = 0x02
EMPTY_MACS = frozenset({"00:00:00:00:00:00", "ff:ff:ff:ff:ff:ff"})
PREFIX_LENGTHS = (8, 5)


class DeviceKind(Enum):
    VIRTUAL = "virtual"
    CONTAINER = "container"
    SINGLE_BOARD = "single-board"
    NETWORK = "network"
    STORAGE = "storage"
    IOT = "iot"

    @property
    def label(self) -> str:
        return {
            DeviceKind.VIRTUAL: "máquina virtual",
            DeviceKind.CONTAINER: "provável contêiner",
            DeviceKind.SINGLE_BOARD: "computador de placa única",
            DeviceKind.NETWORK: "fabricante de equipamentos de rede",
            DeviceKind.STORAGE: "fabricante de armazenamento em rede",
            DeviceKind.IOT: "chip Wi-Fi comum em dispositivos IoT",
        }[self]


class MacKind(Enum):
    UNIVERSAL = "universal"
    LOCAL = "local"
    GROUP = "group"


@dataclass(frozen=True, slots=True)
class Vendor:
    prefix: str
    name: str
    kind: DeviceKind

    @property
    def label(self) -> str:
        return f"{self.name} ({self.kind.label})"


@dataclass(frozen=True, slots=True)
class Hardware:
    mac: str
    vendor: Vendor | None = None

    @property
    def mac_kind(self) -> MacKind:
        first = int(self.mac[:2], 16)
        if first & GROUP_BIT:
            return MacKind.GROUP
        return MacKind.LOCAL if first & LOCAL_BIT else MacKind.UNIVERSAL

    @property
    def label(self) -> str:
        if self.vendor is not None:
            return self.vendor.label
        return {
            MacKind.GROUP: "endereço de grupo (multicast)",
            MacKind.LOCAL: "endereço aleatório ou virtual",
            MacKind.UNIVERSAL: "fabricante fora da tabela",
        }[self.mac_kind]


def normalize_mac(text: str) -> str | None:
    mac = text.strip().lower().replace("-", ":")
    if not MAC_PATTERN.fullmatch(mac) or mac in EMPTY_MACS:
        return None
    return mac


class VendorCatalog:
    def __init__(self, vendors: Iterable[Vendor]) -> None:
        self._vendors: dict[str, Vendor] = {}
        for vendor in vendors:
            if not PREFIX_PATTERN.fullmatch(vendor.prefix):
                raise VendorCatalogError(f"Prefixo inválido na tabela de fabricantes: {vendor.prefix!r}")
            if vendor.prefix in self._vendors:
                raise VendorCatalogError(f"Prefixo repetido na tabela de fabricantes: {vendor.prefix}")
            self._vendors[vendor.prefix] = vendor

    def __len__(self) -> int:
        return len(self._vendors)

    def identify(self, mac: str) -> Hardware:
        for length in PREFIX_LENGTHS:
            vendor = self._vendors.get(mac[:length])
            if vendor is not None:
                return Hardware(mac, vendor)
        return Hardware(mac)

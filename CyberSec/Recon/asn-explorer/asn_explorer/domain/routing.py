from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from enum import Enum

Network = ipaddress.IPv4Network | ipaddress.IPv6Network


@dataclass(frozen=True, slots=True)
class IpOrigin:
    address: str
    prefix: str
    asns: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class RoutingOverview:
    holder: str
    announced: bool | None
    block: str = ""


@dataclass(frozen=True, slots=True)
class AnnouncedPrefix:
    network: Network
    active: bool

    @property
    def text(self) -> str:
        return str(self.network)


@dataclass(frozen=True, slots=True)
class PrefixReport:
    prefixes: tuple[AnnouncedPrefix, ...]
    window_start: str = ""
    window_end: str = ""
    discarded: int = 0
    truncated: bool = False
    data_end: str = ""

    @property
    def lagging(self) -> bool:
        return bool(self.data_end and self.window_end and self.data_end < self.window_end)

    @property
    def ipv4(self) -> tuple[AnnouncedPrefix, ...]:
        return tuple(item for item in self.prefixes if item.network.version == 4)

    @property
    def ipv6(self) -> tuple[AnnouncedPrefix, ...]:
        return tuple(item for item in self.prefixes if item.network.version == 6)

    @property
    def withdrawn(self) -> tuple[AnnouncedPrefix, ...]:
        return tuple(item for item in self.prefixes if not item.active)

    @property
    def ipv4_addresses(self) -> int:
        networks = [item.network for item in self.prefixes if isinstance(item.network, ipaddress.IPv4Network)]
        return sum(network.num_addresses for network in ipaddress.collapse_addresses(networks))

    @property
    def ipv6_slash48(self) -> int:
        networks = [item.network for item in self.prefixes if isinstance(item.network, ipaddress.IPv6Network)]
        return sum(
            1 << (48 - network.prefixlen) if network.prefixlen <= 48 else 0
            for network in ipaddress.collapse_addresses(networks)
        )


class NeighbourPosition(Enum):
    LEFT = "left"
    RIGHT = "right"
    UNCERTAIN = "uncertain"

    @property
    def label(self) -> str:
        return {
            NeighbourPosition.LEFT: "à esquerda (provável trânsito ou par)",
            NeighbourPosition.RIGHT: "à direita (provável cliente)",
            NeighbourPosition.UNCERTAIN: "posição incerta",
        }[self]

    @property
    def short_label(self) -> str:
        return {
            NeighbourPosition.LEFT: "esquerda",
            NeighbourPosition.RIGHT: "direita",
            NeighbourPosition.UNCERTAIN: "incerta",
        }[self]


@dataclass(frozen=True, slots=True)
class Neighbour:
    asn: int
    position: NeighbourPosition
    power: int
    ipv4_peers: int
    ipv6_peers: int


@dataclass(frozen=True, slots=True)
class NeighbourReport:
    neighbours: tuple[Neighbour, ...]
    window_end: str = ""
    discarded: int = 0

    def count(self, position: NeighbourPosition) -> int:
        return sum(1 for neighbour in self.neighbours if neighbour.position is position)

from __future__ import annotations

import ipaddress
from dataclasses import dataclass

from network_mapper.domain.scope import IpAddress


@dataclass(frozen=True, slots=True)
class ConnectedRoute:
    interface: str
    network: ipaddress.IPv4Network
    metric: int = 0


@dataclass(frozen=True, slots=True)
class DefaultRoute:
    interface: str
    gateway: ipaddress.IPv4Address
    metric: int = 0


@dataclass(frozen=True, slots=True)
class HostContext:
    available: bool
    connected: tuple[ConnectedRoute, ...] = ()
    defaults: tuple[DefaultRoute, ...] = ()
    addresses: tuple[IpAddress, ...] = ()

    @property
    def primary_default(self) -> DefaultRoute | None:
        return min(self.defaults, key=lambda route: route.metric, default=None)

    @property
    def gateways(self) -> tuple[ipaddress.IPv4Address, ...]:
        ordered = sorted(self.defaults, key=lambda route: route.metric)
        return tuple(dict.fromkeys(route.gateway for route in ordered))


@dataclass(frozen=True, slots=True)
class Neighbor:
    address: IpAddress
    mac: str
    interface: str


@dataclass(frozen=True, slots=True)
class NeighborReading:
    available: bool
    neighbors: tuple[Neighbor, ...] = ()

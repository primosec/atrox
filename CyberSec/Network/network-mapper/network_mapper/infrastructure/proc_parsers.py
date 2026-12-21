from __future__ import annotations

import ipaddress
import re
from collections.abc import Iterator

from network_mapper.domain.environment import ConnectedRoute, DefaultRoute, Neighbor
from network_mapper.domain.hardware import normalize_mac
from network_mapper.domain.scope import canonical

ROUTE_UP = 0x0001
ROUTE_GATEWAY = 0x0002
ROUTE_HOST = 0x0004
ROUTE_REJECT = 0x0200
ROUTE_FIELDS = 8
ARP_COMPLETE = 0x02
ARP_ETHERNET = 0x1
ARP_FIELDS = 6
INET6_FIELDS = 6
HEX_WORD = re.compile(r"[0-9A-Fa-f]{8}")
HEX_INET6 = re.compile(r"[0-9a-f]{32}")
INTERFACE = re.compile(r"[A-Za-z0-9_.:@-]{1,32}")
TRIE_ADDRESS = re.compile(r"\s*\|--\s+(\d{1,3}(?:\.\d{1,3}){3})\s*")
TRIE_LOCAL_HOST = re.compile(r"\s*/32 host LOCAL\s*")


def parse_routes(text: str) -> tuple[tuple[ConnectedRoute, ...], tuple[DefaultRoute, ...]]:
    connected: list[ConnectedRoute] = []
    defaults: list[DefaultRoute] = []
    for fields in _rows(text, ROUTE_FIELDS):
        route = _route(fields)
        if isinstance(route, ConnectedRoute):
            connected.append(route)
        elif isinstance(route, DefaultRoute):
            defaults.append(route)
    return tuple(connected), tuple(defaults)


def parse_local_ipv4(text: str) -> tuple[ipaddress.IPv4Address, ...]:
    found: dict[ipaddress.IPv4Address, None] = {}
    last: str | None = None
    for line in text.splitlines():
        match = TRIE_ADDRESS.fullmatch(line)
        if match is not None:
            last = match.group(1)
        elif last is not None and TRIE_LOCAL_HOST.fullmatch(line):
            address = _ipv4_text(last)
            if address is not None:
                found[address] = None
    return tuple(found)


def parse_local_ipv6(text: str) -> tuple[ipaddress.IPv6Address, ...]:
    found: dict[ipaddress.IPv6Address, None] = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) >= INET6_FIELDS and HEX_INET6.fullmatch(fields[0]):
            found[ipaddress.IPv6Address(int(fields[0], 16))] = None
    return tuple(found)


def parse_arp(text: str) -> tuple[Neighbor, ...]:
    neighbors: dict[str, Neighbor] = {}
    for fields in _rows(text, ARP_FIELDS):
        neighbor = _neighbor(fields)
        if neighbor is not None:
            neighbors.setdefault(str(neighbor.address), neighbor)
    return tuple(neighbors.values())


def _rows(text: str, minimum: int) -> Iterator[list[str]]:
    for line in text.splitlines()[1:]:
        fields = line.split()
        if len(fields) >= minimum:
            yield fields


def _route(fields: list[str]) -> ConnectedRoute | DefaultRoute | None:
    interface, destination, gateway, flags_text, _, _, metric_text, mask = fields[:ROUTE_FIELDS]
    flags = _hex(flags_text)
    if not INTERFACE.fullmatch(interface) or flags is None or not flags & ROUTE_UP or flags & ROUTE_REJECT:
        return None
    if not all(HEX_WORD.fullmatch(value) for value in (destination, gateway, mask)) or not metric_text.isdigit():
        return None
    metric = int(metric_text)
    if flags & ROUTE_GATEWAY:
        if _little_endian(destination) != 0 or _little_endian(mask) != 0:
            return None
        return DefaultRoute(interface, ipaddress.IPv4Address(_little_endian(gateway)), metric)
    if flags & ROUTE_HOST or _little_endian(mask) == 0:
        return None
    try:
        network = ipaddress.IPv4Network(
            (ipaddress.IPv4Address(_little_endian(destination)), str(ipaddress.IPv4Address(_little_endian(mask))))
        )
    except ValueError:
        return None
    return ConnectedRoute(interface, network, metric)


def _neighbor(fields: list[str]) -> Neighbor | None:
    address_text, hardware_type, flags_text, mac_text, _, interface = fields[:ARP_FIELDS]
    flags = _hex(flags_text)
    if _hex(hardware_type) != ARP_ETHERNET or flags is None or not flags & ARP_COMPLETE:
        return None
    address = _ipv4_text(address_text)
    mac = normalize_mac(mac_text)
    if address is None or mac is None or not INTERFACE.fullmatch(interface):
        return None
    return Neighbor(canonical(address), mac, interface)


def _hex(text: str) -> int | None:
    try:
        return int(text, 16)
    except ValueError:
        return None


def _little_endian(text: str) -> int:
    return int.from_bytes(bytes.fromhex(text), "little")


def _ipv4_text(text: str) -> ipaddress.IPv4Address | None:
    try:
        return ipaddress.IPv4Address(text)
    except ValueError:
        return None

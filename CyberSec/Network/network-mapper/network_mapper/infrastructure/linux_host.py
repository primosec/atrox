from __future__ import annotations

import ipaddress
import socket
from pathlib import Path

from network_mapper.domain.environment import HostContext, NeighborReading
from network_mapper.domain.scope import IpAddress, canonical
from network_mapper.infrastructure.proc_parsers import parse_arp, parse_local_ipv4, parse_local_ipv6, parse_routes

PROC_ROOT = Path("/proc")
MAX_PROC_BYTES = 4 * 1_024 * 1_024
DISCARD_PORT = 9


class LinuxHostEnvironment:
    def __init__(self, proc_root: Path = PROC_ROOT) -> None:
        self._net = proc_root / "net"

    def context(self) -> HostContext:
        routes = self._read("route")
        if routes is None:
            return HostContext(available=False, addresses=self._addresses())
        connected, defaults = parse_routes(routes)
        return HostContext(True, connected, defaults, self._addresses())

    def neighbors(self) -> NeighborReading:
        text = self._read("arp")
        if text is None:
            return NeighborReading(available=False)
        return NeighborReading(True, parse_arp(text))

    def source_address(self, destination: IpAddress) -> IpAddress | None:
        family = socket.AF_INET6 if destination.version == 6 else socket.AF_INET
        try:
            with socket.socket(family, socket.SOCK_DGRAM) as route_probe:
                route_probe.connect((str(destination), DISCARD_PORT))
                return canonical(ipaddress.ip_address(str(route_probe.getsockname()[0]).partition("%")[0]))
        except (OSError, ValueError):
            return None

    def _addresses(self) -> tuple[IpAddress, ...]:
        ipv4 = parse_local_ipv4(self._read("fib_trie") or "")
        ipv6 = parse_local_ipv6(self._read("if_inet6") or "")
        return (*ipv4, *ipv6)

    def _read(self, name: str) -> str | None:
        try:
            with (self._net / name).open("rb") as stream:
                data = stream.read(MAX_PROC_BYTES)
        except OSError:
            return None
        return data.decode("utf-8", errors="replace")

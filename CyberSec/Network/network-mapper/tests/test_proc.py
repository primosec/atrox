from __future__ import annotations

import ipaddress
import socket
from pathlib import Path

import pytest

from network_mapper.domain.environment import ConnectedRoute, DefaultRoute
from network_mapper.infrastructure.linux_host import LinuxHostEnvironment
from network_mapper.infrastructure.proc_parsers import parse_arp, parse_local_ipv4, parse_local_ipv6, parse_routes
from tests.samples import ARP, FIB_TRIE, IF_INET6, ROUTE


def test_routes_are_parsed_from_little_endian_hex() -> None:
    connected, defaults = parse_routes(ROUTE)

    assert connected == (
        ConnectedRoute("docker0", ipaddress.IPv4Network("172.17.0.0/16"), 0),
        ConnectedRoute("eth0", ipaddress.IPv4Network("192.168.10.0/24"), 100),
        ConnectedRoute("wlan0", ipaddress.IPv4Network("10.20.0.0/22"), 600),
        ConnectedRoute("eth1", ipaddress.IPv4Network("203.0.113.0/24"), 0),
    )
    assert defaults == (
        DefaultRoute("eth0", ipaddress.IPv4Address("192.168.10.1"), 100),
        DefaultRoute("wlan0", ipaddress.IPv4Address("10.20.0.1"), 600),
    )


@pytest.mark.parametrize("text", ["", "cabeçalho\n", "cabeçalho\neth0 1 2\n", "\x00\xff"])
def test_routes_tolerate_garbage(text: str) -> None:
    assert parse_routes(text) == ((), ())


def test_local_addresses_come_from_fib_trie_and_if_inet6() -> None:
    assert [str(address) for address in parse_local_ipv4(FIB_TRIE)] == ["127.0.0.1", "192.168.10.20", "10.20.0.7"]
    assert [str(address) for address in parse_local_ipv6(IF_INET6)] == ["::1", "fd00::14", "fe80::14"]


def test_arp_keeps_only_complete_ethernet_entries() -> None:
    neighbors = parse_arp(ARP)

    assert [(str(item.address), item.mac, item.interface) for item in neighbors] == [
        ("192.168.10.1", "50:c7:bf:00:00:01", "eth0"),
        ("192.168.10.30", "52:54:00:12:34:56", "eth0"),
        ("192.168.10.31", "02:42:ac:11:00:02", "eth0"),
        ("192.168.10.32", "3a:11:22:33:44:55", "eth0"),
        ("10.20.0.1", "b8:27:eb:aa:bb:cc", "wlan0"),
    ]


def test_environment_reads_the_proc_files(proc_root: Path) -> None:
    environment = LinuxHostEnvironment(proc_root)

    context = environment.context()
    reading = environment.neighbors()

    assert context.available
    assert context.primary_default == DefaultRoute("eth0", ipaddress.IPv4Address("192.168.10.1"), 100)
    assert context.gateways == (ipaddress.IPv4Address("192.168.10.1"), ipaddress.IPv4Address("10.20.0.1"))
    assert ipaddress.IPv4Address("192.168.10.20") in context.addresses
    assert ipaddress.IPv6Address("fd00::14") in context.addresses
    assert reading.available
    assert len(reading.neighbors) == 5


def test_environment_without_proc(tmp_path: Path) -> None:
    environment = LinuxHostEnvironment(tmp_path / "inexistente")

    assert not environment.context().available
    assert not environment.neighbors().available


def test_huge_proc_file_is_read_up_to_the_limit(proc_root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("network_mapper.infrastructure.linux_host.MAX_PROC_BYTES", 200)

    reading = LinuxHostEnvironment(proc_root).neighbors()

    assert reading.available
    assert len(reading.neighbors) == 1


def test_source_address_uses_a_udp_route_lookup_on_loopback() -> None:
    environment = LinuxHostEnvironment()

    assert environment.source_address(ipaddress.IPv4Address("127.0.0.1")) == ipaddress.IPv4Address("127.0.0.1")


def test_source_address_failure_is_none(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_args: object) -> None:
        raise OSError(101, "Network is unreachable")

    monkeypatch.setattr(socket.socket, "connect", fail)

    assert LinuxHostEnvironment().source_address(ipaddress.IPv4Address("10.0.0.1")) is None


def test_udp_route_lookup_sends_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[object] = []
    monkeypatch.setattr(socket.socket, "send", lambda *args: sent.append(args))

    LinuxHostEnvironment().source_address(ipaddress.IPv4Address("127.0.0.1"))

    assert sent == []

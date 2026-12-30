from __future__ import annotations

import ipaddress
from pathlib import Path

import pytest

from port_inventory.domain.errors import (
    InvalidOptionError,
    InvalidTargetError,
    OutOfScopeError,
    ServiceCatalogError,
)
from port_inventory.domain.ports import describe_ports, parse_ports
from port_inventory.domain.scope import Scope, ensure_in_scope, ensure_network_in_scope
from port_inventory.domain.services import PortSet
from port_inventory.domain.target import TargetKind, hosts_of, parse_target
from port_inventory.infrastructure.service_loader import load_services


@pytest.mark.parametrize(
    ("raw", "kind", "label"),
    [
        (" 192.168.1.10 ", TargetKind.ADDRESS, "192.168.1.10"),
        ("[::1]", TargetKind.ADDRESS, "::1"),
        ("::ffff:10.0.0.1", TargetKind.ADDRESS, "10.0.0.1"),
        ("192.168.1.77/24", TargetKind.NETWORK, "192.168.1.0/24"),
        ("fd00::/120", TargetKind.NETWORK, "fd00::/120"),
        ("Servidor.Lab.", TargetKind.HOSTNAME, "servidor.lab"),
        ("maçã.lab", TargetKind.HOSTNAME, "xn--ma-tiap.lab"),
    ],
)
def test_targets_are_normalized(raw: str, kind: TargetKind, label: str) -> None:
    target = parse_target(raw)

    assert target.kind is kind
    assert target.label == label


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "http://host",
        "fe80::1%eth0",
        "10.0.0.0/16",
        "10.0.0.0/99",
        "2130706433",
        "0x7f000001",
        "0x7f.1",
        "127.1",
        "host nome",
        "host\x1b[2J",
        "-host",
        "a..b",
        "a" * 254,
    ],
)
def test_invalid_targets_are_refused(raw: str) -> None:
    with pytest.raises(InvalidTargetError):
        parse_target(raw)


def test_network_hosts_exclude_network_and_broadcast() -> None:
    hosts = hosts_of(ipaddress.ip_network("192.168.1.0/30"))

    assert [str(host) for host in hosts] == ["192.168.1.1", "192.168.1.2"]
    assert len(hosts_of(ipaddress.ip_network("10.0.0.5/32"))) == 1


@pytest.mark.parametrize("raw", ["127.0.0.1", "10.1.2.3", "172.31.255.1", "192.168.0.1", "::1", "fd12::1"])
def test_private_addresses_are_lab(raw: str) -> None:
    assert ensure_in_scope(ipaddress.ip_address(raw), authorized_public=False) is Scope.LAB


@pytest.mark.parametrize("raw", ["8.8.8.8", "172.32.0.1", "2606:4700::1"])
def test_public_addresses_need_declared_authorization(raw: str) -> None:
    address = ipaddress.ip_address(raw)

    with pytest.raises(OutOfScopeError, match="authorized-public"):
        ensure_in_scope(address, authorized_public=False)
    assert ensure_in_scope(address, authorized_public=True) is Scope.PUBLIC


@pytest.mark.parametrize(
    "raw", ["0.0.0.0", "169.254.1.1", "100.64.0.1", "224.0.0.1", "255.255.255.255", "fe80::1", "ff02::1", "::"]
)
def test_special_addresses_are_never_tested(raw: str) -> None:
    with pytest.raises(OutOfScopeError, match="especial"):
        ensure_in_scope(ipaddress.ip_address(raw), authorized_public=True)


@pytest.mark.parametrize(
    "raw", ["169.254.169.254", "168.63.129.16", "100.100.100.200", "fd00:ec2::254", "fd00:ec2::23", "fd20:ce::254"]
)
def test_cloud_metadata_is_never_tested(raw: str) -> None:
    with pytest.raises(OutOfScopeError, match="metadados de nuvem"):
        ensure_in_scope(ipaddress.ip_address(raw), authorized_public=True)


def test_networks_with_cloud_metadata_are_refused() -> None:
    for raw in ("fd00:ec2::/120", "fd20:ce::200/120"):
        with pytest.raises(OutOfScopeError, match="metadados de nuvem"):
            ensure_network_in_scope(ipaddress.ip_network(raw))


def test_only_fully_private_networks_are_accepted() -> None:
    assert ensure_network_in_scope(ipaddress.ip_network("10.9.8.0/24")) is Scope.LAB
    assert ensure_network_in_scope(ipaddress.ip_network("fd00::/120")) is Scope.LAB
    for raw in ("8.8.8.0/24", "2606:4700::/120", "169.254.0.0/24", "::ffff:8.8.8.0/120"):
        with pytest.raises(OutOfScopeError):
            ensure_network_in_scope(ipaddress.ip_network(raw))


def test_ports_are_parsed_sorted_and_deduplicated() -> None:
    assert parse_ports("443, 22,80-82,81") == (22, 80, 81, 82, 443)
    assert describe_ports((443, 80, 81, 82, 22)) == "22,80-82,443"
    assert len(parse_ports("1-65535")) == 65_535


@pytest.mark.parametrize(
    "spec", ["", " ", ",", "22,", "0", "65536", "10-5", "a", "-5", "1-2-3", "٢٢", "1," * 600, "99999"]
)
def test_invalid_ports_are_refused(spec: str) -> None:
    with pytest.raises(InvalidOptionError):
        parse_ports(spec)


def test_real_catalog_is_valid_and_grouped() -> None:
    catalog = load_services()

    assert len(catalog.ports(PortSet.COMMON)) == len(catalog) >= 90
    assert len(catalog.ports(PortSet.SYSTEM)) == 1_024
    assert 443 in catalog.ports(PortSet.WEB)
    assert 5432 in catalog.ports(PortSet.DATABASE)
    assert 22 in catalog.ports(PortSet.REMOTE)
    docker = catalog.find(2375)
    assert docker is not None
    assert "sem autenticação" in docker.attention
    assert catalog.find(4) is None


@pytest.mark.parametrize(
    "content",
    [
        "lixo",
        "services = []",
        'extra = 1\n[[services]]\nport = 1\nname = "a"\ngroup = "web"',
        '[[services]]\nport = 0\nname = "a"\ngroup = "web"',
        '[[services]]\nport = true\nname = "a"\ngroup = "web"',
        '[[services]]\nport = 1\nname = ""\ngroup = "web"',
        '[[services]]\nport = 1\nname = "a"\ngroup = "x"',
        '[[services]]\nport = 1\nname = "a"\ngroup = "web"\ncolor = "x"',
        '[[services]]\nport = 1\nname = "a"\ngroup = "web"\n[[services]]\nport = 1\nname = "b"\ngroup = "web"',
    ],
)
def test_invalid_catalogs_are_refused(content: str, tmp_path: Path) -> None:
    path = tmp_path / "services.toml"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ServiceCatalogError):
        load_services(path)

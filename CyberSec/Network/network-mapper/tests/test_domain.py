from __future__ import annotations

import ipaddress
from dataclasses import replace
from pathlib import Path

import pytest

from network_mapper.domain.environment import ConnectedRoute, DefaultRoute, HostContext
from network_mapper.domain.errors import InvalidTargetError, LocalNetworkError, OutOfScopeError, VendorCatalogError
from network_mapper.domain.hardware import DeviceKind, Hardware, MacKind, Vendor, VendorCatalog, normalize_mac
from network_mapper.domain.local_networks import select_local_networks
from network_mapper.domain.scope import is_allowed, is_private_network
from network_mapper.domain.target import MapTarget, TargetKind, hosts_of, parse_target
from network_mapper.infrastructure.vendor_loader import load_vendors
from tests.fakes import CONTEXT, GATEWAY, LAN, THIS_COMPUTER


@pytest.mark.parametrize(
    ("raw", "kind", "label", "networks"),
    [
        (" 192.168.1.10 ", TargetKind.ADDRESS, "192.168.1.10", ["192.168.1.10/32"]),
        ("[::1]", TargetKind.ADDRESS, "::1", ["::1/128"]),
        ("::ffff:10.0.0.1", TargetKind.ADDRESS, "10.0.0.1", ["10.0.0.1/32"]),
        ("192.168.1.77/24", TargetKind.NETWORK, "192.168.1.0/24", ["192.168.1.0/24"]),
        ("10.4.0.0/22", TargetKind.NETWORK, "10.4.0.0/22", ["10.4.0.0/22"]),
        ("::ffff:192.168.1.0/120", TargetKind.NETWORK, "192.168.1.0/24", ["192.168.1.0/24"]),
        ("fd00::/120", TargetKind.NETWORK, "fd00::/120", ["fd00::/120"]),
        ("127.0.0.0/29", TargetKind.NETWORK, "127.0.0.0/29", ["127.0.0.0/29"]),
    ],
)
def test_targets_are_normalized(raw: str, kind: TargetKind, label: str, networks: list[str]) -> None:
    target = parse_target(raw)

    assert target.kind is kind
    assert target.label == label
    assert [str(network) for network in target.networks] == networks


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "fe80::1%eth0",
        "10.0.0.0/21",
        "fd00::/119",
        "10.0.0.0/99",
        "2130706433",
        "0x7f000001",
        "127.1",
        "servidor.lab",
        "http://10.0.0.1",
        "10.0.0.1 10.0.0.2",
        "10.0.0.1\x1b[2J",
        "1" * 65,
    ],
)
def test_invalid_targets_are_refused(raw: str) -> None:
    with pytest.raises(InvalidTargetError):
        parse_target(raw)


@pytest.mark.parametrize(
    "raw",
    [
        "8.8.8.8",
        "8.8.8.0/24",
        "172.32.0.0/24",
        "2606:4700::1",
        "2606:4700::/120",
        "::ffff:8.8.8.8",
        "::ffff:8.8.8.0/120",
        "169.254.169.254",
        "169.254.0.0/24",
        "100.64.0.1",
        "224.0.0.1",
        "0.0.0.0",
        "255.255.255.255",
        "fe80::1",
        "ff02::1",
        "::",
        "192.0.2.1",
    ],
)
def test_public_and_special_addresses_are_out_of_scope(raw: str) -> None:
    with pytest.raises(OutOfScopeError):
        parse_target(raw)


@pytest.mark.parametrize(
    "raw", ["fd00:ec2::254", "168.63.129.16", "fd20:ce::254", "fd00:ec2::/120", "fd20:ce::200/120"]
)
def test_cloud_metadata_is_never_mapped(raw: str) -> None:
    with pytest.raises(OutOfScopeError, match="metadados de nuvem"):
        parse_target(raw)


def test_local_selection_ignores_cloud_metadata() -> None:
    assert not is_allowed(ipaddress.ip_address("fd00:ec2::254"))
    assert not is_private_network(ipaddress.ip_network("fd00:ec2::/64"))
    assert is_private_network(ipaddress.ip_network("fd00:abcd::/64"))


def test_host_counts() -> None:
    assert len(hosts_of(parse_target("10.4.0.0/22"))) == 1_022
    assert len(hosts_of(parse_target("fd00::/120"))) == 255
    assert [str(host) for host in hosts_of(parse_target("10.0.0.5"))] == ["10.0.0.5"]


def test_target_over_the_host_limit_is_refused() -> None:
    networks = (ipaddress.ip_network("10.0.0.0/22"), ipaddress.ip_network("10.0.4.0/30"))

    with pytest.raises(InvalidTargetError, match="1022 hosts"):
        MapTarget(TargetKind.LOCAL, "x", networks)
    with pytest.raises(OutOfScopeError):
        MapTarget(TargetKind.LOCAL, "x", (ipaddress.ip_network("8.8.8.0/24"),))
    with pytest.raises(InvalidTargetError):
        MapTarget(TargetKind.LOCAL, "x", ())


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("52:54:00:AB:CD:EF", "52:54:00:ab:cd:ef"),
        ("08-00-27-00-00-01", "08:00:27:00:00:01"),
        ("00:00:00:00:00:00", None),
        ("ff:ff:ff:ff:ff:ff", None),
        ("52:54:00:ab:cd", None),
        ("zz:54:00:ab:cd:ef", None),
    ],
)
def test_mac_normalization(raw: str, expected: str | None) -> None:
    assert normalize_mac(raw) == expected


def test_mac_kinds() -> None:
    assert Hardware("00:11:22:33:44:55").mac_kind is MacKind.UNIVERSAL
    assert Hardware("3a:11:22:33:44:55").mac_kind is MacKind.LOCAL
    assert Hardware("01:00:5e:00:00:01").mac_kind is MacKind.GROUP
    assert Hardware("3a:11:22:33:44:55").label == "endereço aleatório ou virtual"
    assert Hardware("00:11:22:33:44:55").label == "fabricante fora da tabela"
    assert Hardware("01:00:5e:00:00:01").label == "endereço de grupo (multicast)"


def test_real_vendor_table_is_valid_and_identifies() -> None:
    vendors = load_vendors()

    assert len(vendors) >= 30
    expected = {
        "52:54:00:12:34:56": ("QEMU/KVM", DeviceKind.VIRTUAL),
        "08:00:27:12:34:56": ("VirtualBox", DeviceKind.VIRTUAL),
        "00:50:56:12:34:56": ("VMware", DeviceKind.VIRTUAL),
        "00:15:5d:12:34:56": ("Hyper-V", DeviceKind.VIRTUAL),
        "02:42:ac:11:00:02": ("Docker", DeviceKind.CONTAINER),
        "b8:27:eb:12:34:56": ("Raspberry Pi", DeviceKind.SINGLE_BOARD),
        "dc:a6:32:12:34:56": ("Raspberry Pi", DeviceKind.SINGLE_BOARD),
    }
    for mac, (name, kind) in expected.items():
        vendor = vendors.identify(mac).vendor
        assert vendor is not None
        assert (vendor.name, vendor.kind) == (name, kind)
    assert vendors.identify("02:43:ac:11:00:02").vendor is None
    assert vendors.identify("02:43:ac:11:00:02").label == "endereço aleatório ou virtual"


def test_catalog_refuses_bad_prefixes() -> None:
    with pytest.raises(VendorCatalogError):
        VendorCatalog([Vendor("52:54:00", "a", DeviceKind.VIRTUAL), Vendor("52:54:00", "b", DeviceKind.VIRTUAL)])
    with pytest.raises(VendorCatalogError):
        VendorCatalog([Vendor("52:54", "a", DeviceKind.VIRTUAL), Vendor("5", "b", DeviceKind.VIRTUAL)])


@pytest.mark.parametrize(
    "content",
    [
        "lixo",
        "vendors = []",
        'extra = 1\n[[vendors]]\nprefix = "52:54:00"\nname = "a"\nkind = "virtual"',
        '[[vendors]]\nprefix = "52:54:00"\nname = "a"',
        '[[vendors]]\nprefix = "52:54:00"\nname = "a"\nkind = "virtual"\ncolor = "x"',
        '[[vendors]]\nprefix = "52:54:0"\nname = "a"\nkind = "virtual"',
        '[[vendors]]\nprefix = "52:54:AA"\nname = "a"\nkind = "virtual"',
        '[[vendors]]\nprefix = 1\nname = "a"\nkind = "virtual"',
        '[[vendors]]\nprefix = "52:54:00"\nname = ""\nkind = "virtual"',
        '[[vendors]]\nprefix = "52:54:00"\nname = "a\\u001b"\nkind = "virtual"',
        '[[vendors]]\nprefix = "52:54:00"\nname = "a"\nkind = "phone"',
    ],
)
def test_invalid_vendor_tables_are_refused(content: str, tmp_path: Path) -> None:
    path = tmp_path / "vendors.toml"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(VendorCatalogError):
        load_vendors(path)


def test_local_selection_follows_the_default_route() -> None:
    target = select_local_networks(CONTEXT, THIS_COMPUTER)

    assert target.kind is TargetKind.LOCAL
    assert target.networks == (LAN,)
    assert target.notes[0] == (
        "Rede escolhida pela rota padrão: interface eth0, gateway 192.168.10.1, este computador 192.168.10.20"
    )
    assert "172.17.0.0/16 (docker0)" in target.notes[1]


def test_large_local_network_is_reduced_around_this_computer() -> None:
    wide = ipaddress.IPv4Network("10.0.0.0/16")
    context = HostContext(
        True,
        (ConnectedRoute("eth0", wide),),
        (DefaultRoute("eth0", ipaddress.IPv4Address("10.0.0.1")),),
        (ipaddress.IPv4Address("10.0.37.5"),),
    )

    target = select_local_networks(context, None)

    assert target.networks == (ipaddress.IPv4Network("10.0.37.0/24"),)
    assert "mapeada só a 10.0.37.0/24" in target.notes[1]


def test_large_local_network_without_own_address_is_skipped() -> None:
    context = HostContext(
        True,
        (ConnectedRoute("eth0", ipaddress.IPv4Network("10.0.0.0/16")), ConnectedRoute("eth0", LAN)),
        (DefaultRoute("eth0", GATEWAY),),
    )

    target = select_local_networks(context, None)

    assert target.networks == (LAN,)
    assert "não contém endereço deste computador" in target.notes[1]


def test_local_selection_without_default_route() -> None:
    single = HostContext(True, (ConnectedRoute("eth0", LAN),))
    assert select_local_networks(single, None).networks == (LAN,)

    with pytest.raises(LocalNetworkError, match="Sem rota padrão"):
        select_local_networks(replace(CONTEXT, defaults=()), None)


def test_local_selection_refusals() -> None:
    with pytest.raises(LocalNetworkError, match="/proc/net"):
        select_local_networks(HostContext(available=False), None)
    public = HostContext(
        True,
        (ConnectedRoute("eth0", ipaddress.IPv4Network("203.0.113.0/24")),),
        (DefaultRoute("eth0", ipaddress.IPv4Address("203.0.113.1")),),
    )
    with pytest.raises(LocalNetworkError, match="Nenhuma rede privada"):
        select_local_networks(public, None)


def test_local_selection_respects_the_host_limit() -> None:
    first, second = ipaddress.IPv4Network("10.1.0.0/22"), ipaddress.IPv4Network("10.2.0.0/24")
    context = HostContext(
        True,
        (ConnectedRoute("eth0", first), ConnectedRoute("eth0", second)),
        (DefaultRoute("eth0", ipaddress.IPv4Address("10.1.0.1")),),
    )

    target = select_local_networks(context, None)

    assert target.networks == (first,)
    assert any("não cabe no limite" in note for note in target.notes)

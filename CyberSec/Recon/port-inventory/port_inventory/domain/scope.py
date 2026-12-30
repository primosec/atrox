from __future__ import annotations

import ipaddress
from enum import Enum

from port_inventory.domain.errors import OutOfScopeError

IpAddress = ipaddress.IPv4Address | ipaddress.IPv6Address
IpNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network

LAB_NETWORKS: tuple[IpNetwork, ...] = (
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
)

CLOUD_METADATA_NETWORKS: tuple[IpNetwork, ...] = (
    ipaddress.ip_network("169.254.169.254/32"),
    ipaddress.ip_network("168.63.129.16/32"),
    ipaddress.ip_network("100.100.100.200/32"),
    ipaddress.ip_network("fd00:ec2::/32"),
    ipaddress.ip_network("fd20:ce::254/128"),
)


class Scope(Enum):
    LAB = "lab"
    PUBLIC = "public"

    @property
    def label(self) -> str:
        return {
            Scope.LAB: "laboratório ou rede privada",
            Scope.PUBLIC: "público, com autorização declarada",
        }[self]


def canonical(address: IpAddress) -> IpAddress:
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        return address.ipv4_mapped
    return address


def is_lab(address: IpAddress) -> bool:
    return any(address.version == network.version and address in network for network in LAB_NETWORKS)


def is_cloud_metadata(address: IpAddress) -> bool:
    return any(address.version == network.version and address in network for network in CLOUD_METADATA_NETWORKS)


def ensure_in_scope(address: IpAddress, *, authorized_public: bool) -> Scope:
    if is_cloud_metadata(address):
        raise OutOfScopeError(f"{address} é um serviço de metadados de nuvem: nunca é testado")
    if is_lab(address):
        return Scope.LAB
    if address.is_multicast or not address.is_global:
        raise OutOfScopeError(f"{address} é um endereço especial (não é rede privada nem público): não é testado")
    if not authorized_public:
        raise OutOfScopeError(
            f"{address} é um endereço público. Por padrão só redes privadas e o próprio computador são testados; "
            "com autorização por escrito do dono, use --authorized-public"
        )
    return Scope.PUBLIC


def ensure_network_in_scope(network: IpNetwork) -> Scope:
    if _overlaps_cloud_metadata(network):
        raise OutOfScopeError(f"{network} contém um serviço de metadados de nuvem: nunca é testada")
    if any(_inside(network, lab) for lab in LAB_NETWORKS):
        return Scope.LAB
    raise OutOfScopeError(
        f"{network} não está inteira em rede privada: faixas públicas nunca são aceitas, só um endereço por vez"
    )


def _inside(network: IpNetwork, lab: IpNetwork) -> bool:
    if isinstance(network, ipaddress.IPv4Network) and isinstance(lab, ipaddress.IPv4Network):
        return network.subnet_of(lab)
    if isinstance(network, ipaddress.IPv6Network) and isinstance(lab, ipaddress.IPv6Network):
        return network.subnet_of(lab)
    return False


def _overlaps_cloud_metadata(network: IpNetwork) -> bool:
    return any(_inside(network, metadata) or _inside(metadata, network) for metadata in CLOUD_METADATA_NETWORKS)

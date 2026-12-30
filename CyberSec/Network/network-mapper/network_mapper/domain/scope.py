from __future__ import annotations

import ipaddress

from network_mapper.domain.errors import OutOfScopeError

IpAddress = ipaddress.IPv4Address | ipaddress.IPv6Address
IpNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network

LOOPBACK_NETWORKS: tuple[IpNetwork, ...] = (
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("::1/128"),
)
PRIVATE_NETWORKS: tuple[IpNetwork, ...] = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("fc00::/7"),
)
ALLOWED_NETWORKS: tuple[IpNetwork, ...] = LOOPBACK_NETWORKS + PRIVATE_NETWORKS
CLOUD_METADATA_NETWORKS: tuple[IpNetwork, ...] = (
    ipaddress.ip_network("169.254.169.254/32"),
    ipaddress.ip_network("168.63.129.16/32"),
    ipaddress.ip_network("100.100.100.200/32"),
    ipaddress.ip_network("fd00:ec2::/32"),
    ipaddress.ip_network("fd20:ce::254/128"),
)
SCOPE_LABEL = "rede privada ou o próprio computador"
IPV4_MAPPED_PREFIX = 96


def canonical(address: IpAddress) -> IpAddress:
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        return address.ipv4_mapped
    return address


def canonical_network(network: IpNetwork) -> IpNetwork:
    if isinstance(network, ipaddress.IPv6Network) and network.prefixlen >= IPV4_MAPPED_PREFIX:
        mapped = network.network_address.ipv4_mapped
        if mapped is not None:
            return ipaddress.IPv4Network((mapped, network.prefixlen - IPV4_MAPPED_PREFIX))
    return network


def is_allowed(address: IpAddress) -> bool:
    return not is_cloud_metadata(address) and any(_contains(network, address) for network in ALLOWED_NETWORKS)


def is_cloud_metadata(address: IpAddress) -> bool:
    return any(_contains(network, address) for network in CLOUD_METADATA_NETWORKS)


def is_private_network(network: IpNetwork) -> bool:
    return not _overlaps_cloud_metadata(network) and any(_inside(network, private) for private in PRIVATE_NETWORKS)


def ensure_address_in_scope(address: IpAddress) -> None:
    if is_allowed(address):
        return
    if is_cloud_metadata(address):
        raise OutOfScopeError(f"{address} é um serviço de metadados de nuvem: nunca é testado")
    if address.is_multicast or not address.is_global:
        raise OutOfScopeError(f"{address} é um endereço especial (não é rede privada nem público): nunca é testado")
    raise OutOfScopeError(
        f"{address} é um endereço público: o Network Mapper só mapeia redes privadas e o próprio computador"
    )


def ensure_network_in_scope(network: IpNetwork) -> None:
    if _overlaps_cloud_metadata(network):
        raise OutOfScopeError(f"{network} contém um serviço de metadados de nuvem: nunca é mapeada")
    if any(_inside(network, allowed) for allowed in ALLOWED_NETWORKS):
        return
    raise OutOfScopeError(f"{network} não está inteira em rede privada: redes públicas e especiais nunca são aceitas")


def _contains(network: IpNetwork, address: IpAddress) -> bool:
    return network.version == address.version and address in network


def _inside(network: IpNetwork, allowed: IpNetwork) -> bool:
    if isinstance(network, ipaddress.IPv4Network) and isinstance(allowed, ipaddress.IPv4Network):
        return network.subnet_of(allowed)
    if isinstance(network, ipaddress.IPv6Network) and isinstance(allowed, ipaddress.IPv6Network):
        return network.subnet_of(allowed)
    return False


def _overlaps_cloud_metadata(network: IpNetwork) -> bool:
    return any(_inside(network, metadata) or _inside(metadata, network) for metadata in CLOUD_METADATA_NETWORKS)

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from enum import Enum

from network_mapper.domain.errors import InvalidTargetError
from network_mapper.domain.scope import (
    IpAddress,
    IpNetwork,
    canonical,
    canonical_network,
    ensure_address_in_scope,
    ensure_network_in_scope,
)
from network_mapper.domain.text import printable

MAX_TARGET_LENGTH = 64
MAX_IPV4_ADDRESSES = 1_024
MAX_IPV6_ADDRESSES = 256
MAX_HOSTS = 1_022


class TargetKind(Enum):
    ADDRESS = "address"
    NETWORK = "network"
    LOCAL = "local"


@dataclass(frozen=True, slots=True)
class MapTarget:
    kind: TargetKind
    label: str
    networks: tuple[IpNetwork, ...]
    notes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.networks:
            raise InvalidTargetError("O alvo precisa de pelo menos uma rede")
        for network in self.networks:
            ensure_network_in_scope(network)
            ensure_size(network)
        if len(hosts_of(self)) > MAX_HOSTS:
            raise InvalidTargetError(f"O alvo passa de {MAX_HOSTS} hosts por execução: divida as redes")

    @property
    def host_count(self) -> int:
        return len(hosts_of(self))


def parse_target(raw: str) -> MapTarget:
    text = raw.strip()
    if not text:
        raise InvalidTargetError("Informe o alvo: uma rede privada (192.168.1.0/24), um IP ou --local")
    if len(text) > MAX_TARGET_LENGTH or any(character.isspace() or not character.isprintable() for character in text):
        raise InvalidTargetError(f"Alvo inválido: {printable(text, 80)}")
    if "%" in text:
        raise InvalidTargetError("Endereços IPv6 com zona (%interface) não são aceitos")
    if "/" in text:
        return network_target(_network(text))
    address = _address(text.removeprefix("[").removesuffix("]"))
    ensure_address_in_scope(address)
    return MapTarget(TargetKind.ADDRESS, str(address), (ipaddress.ip_network(address),))


def network_target(network: IpNetwork) -> MapTarget:
    ensure_network_in_scope(network)
    ensure_size(network)
    return MapTarget(TargetKind.NETWORK, str(network), (network,))


def local_target(networks: tuple[IpNetwork, ...], notes: tuple[str, ...]) -> MapTarget:
    return MapTarget(TargetKind.LOCAL, "redes deste computador (--local)", networks, notes)


def ensure_size(network: IpNetwork) -> None:
    if network.version == 4 and network.num_addresses > MAX_IPV4_ADDRESSES:
        raise InvalidTargetError(f"{network} tem mais de {MAX_IPV4_ADDRESSES} endereços: use no máximo /22 em IPv4")
    if network.version == 6 and network.num_addresses > MAX_IPV6_ADDRESSES:
        raise InvalidTargetError(f"{network} tem mais de {MAX_IPV6_ADDRESSES} endereços: use no máximo /120 em IPv6")


def hosts_of(target: MapTarget) -> tuple[IpAddress, ...]:
    return tuple(dict.fromkeys(address for network in target.networks for address in network.hosts()))


def network_of(address: IpAddress, networks: tuple[IpNetwork, ...]) -> IpNetwork | None:
    return next((network for network in networks if address.version == network.version and address in network), None)


def _network(text: str) -> IpNetwork:
    try:
        return canonical_network(ipaddress.ip_network(text, strict=False))
    except ValueError:
        raise InvalidTargetError(f"Rede inválida: {printable(text, 80)}") from None


def _address(text: str) -> IpAddress:
    try:
        return canonical(ipaddress.ip_address(text))
    except ValueError:
        raise InvalidTargetError(
            f"Alvo não reconhecido como IP ou rede: {printable(text, 80)}. Nomes de host não são aceitos"
        ) from None

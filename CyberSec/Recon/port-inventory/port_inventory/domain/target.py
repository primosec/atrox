from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from enum import Enum

from port_inventory.domain.errors import InvalidTargetError
from port_inventory.domain.scope import IpAddress, IpNetwork, canonical
from port_inventory.domain.text import printable

MAX_TARGET_LENGTH = 253
MAX_HOSTS = 256
LABEL = re.compile(r"(?!-)[a-z0-9_-]{1,63}(?<!-)")
NUMERIC_NAME = re.compile(r"(?:0x[0-9a-f]+|[0-9]+)(?:\.(?:0x[0-9a-f]+|[0-9]+))*")


class TargetKind(Enum):
    ADDRESS = "address"
    NETWORK = "network"
    HOSTNAME = "hostname"


@dataclass(frozen=True, slots=True)
class InventoryTarget:
    kind: TargetKind
    label: str
    address: IpAddress | None = None
    network: IpNetwork | None = None


def parse_target(raw: str) -> InventoryTarget:
    text = raw.strip()
    if not text:
        raise InvalidTargetError("Informe o alvo: um IP, uma rede (192.168.0.0/24) ou um nome de host")
    if len(text) > MAX_TARGET_LENGTH or any(character.isspace() or not character.isprintable() for character in text):
        raise InvalidTargetError(f"Alvo inválido: {printable(text, 120)}")
    if "://" in text:
        raise InvalidTargetError("Informe só o host, sem esquema nem caminho")
    if "%" in text:
        raise InvalidTargetError("Endereços IPv6 com zona (%interface) não são aceitos")
    if "/" in text:
        return _network_target(text)
    address = _address(text.removeprefix("[").removesuffix("]"))
    if address is not None:
        return InventoryTarget(TargetKind.ADDRESS, str(address), address=address)
    return InventoryTarget(TargetKind.HOSTNAME, _hostname(text))


def hosts_of(network: IpNetwork) -> tuple[IpAddress, ...]:
    return tuple(network.hosts())


def _network_target(text: str) -> InventoryTarget:
    try:
        network = ipaddress.ip_network(text, strict=False)
    except ValueError:
        raise InvalidTargetError(f"Rede inválida: {printable(text, 120)}") from None
    if network.num_addresses > MAX_HOSTS:
        raise InvalidTargetError(
            f"{network} tem mais de {MAX_HOSTS} endereços: use no máximo /24 em IPv4 ou /120 em IPv6"
        )
    return InventoryTarget(TargetKind.NETWORK, str(network), network=network)


def _address(text: str) -> IpAddress | None:
    try:
        return canonical(ipaddress.ip_address(text))
    except ValueError:
        return None


def _hostname(text: str) -> str:
    name = text.rstrip(".").lower()
    try:
        encoded = name.encode("idna").decode("ascii")
    except UnicodeError:
        raise InvalidTargetError(f"Nome de host inválido: {printable(text, 120)}") from None
    if NUMERIC_NAME.fullmatch(encoded) or not all(LABEL.fullmatch(label) for label in encoded.split(".")):
        raise InvalidTargetError(f"Alvo não reconhecido como IP, rede ou nome de host: {printable(text, 120)}")
    return encoded

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from enum import Enum

from asn_explorer.domain.asn import ASDOT_BASE, ASDOT_PART_MAX, MAX_ASN, format_asn, special_range
from asn_explorer.domain.errors import InvalidTargetError
from asn_explorer.domain.text import printable

MAX_TARGET_LENGTH = 64
ASPLAIN = re.compile(r"(?:asn?)?(\d{1,20})", re.IGNORECASE)
ASDOT = re.compile(r"(?:asn?)?(\d{1,5})\.(\d{1,5})", re.IGNORECASE)
DOMAIN_HINT = re.compile(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", re.IGNORECASE)

IpAddress = ipaddress.IPv4Address | ipaddress.IPv6Address


class TargetKind(Enum):
    ASN = "asn"
    IP = "ip"


@dataclass(frozen=True, slots=True)
class ExplorationTarget:
    kind: TargetKind
    asn: int | None = None
    address: str = ""

    @property
    def label(self) -> str:
        if self.asn is not None:
            return format_asn(self.asn)
        return self.address


def parse_target(raw: str) -> ExplorationTarget:
    text = raw.strip()
    if not text:
        raise InvalidTargetError("Informe o alvo: um ASN (AS13335) ou um endereço IP público")
    if len(text) > MAX_TARGET_LENGTH or any(character.isspace() or not character.isprintable() for character in text):
        raise InvalidTargetError(f"Alvo inválido: {printable(text, MAX_TARGET_LENGTH)}")
    number = _as_number(text)
    if number is not None:
        return ExplorationTarget(TargetKind.ASN, asn=ensure_public_asn(number))
    address = _as_address(text)
    if address is not None:
        return ExplorationTarget(TargetKind.IP, address=ensure_public_address(address))
    if "/" in text:
        raise InvalidTargetError("Informe um endereço IP, não um prefixo: o ASN de origem é buscado por endereço")
    if DOMAIN_HINT.fullmatch(text):
        raise InvalidTargetError(
            "Domínios não são aceitos: informe um ASN ou um IP. O ATROX Recon mostra o ASN de cada IP de um domínio"
        )
    raise InvalidTargetError(f"Alvo não reconhecido como ASN nem como IP: {printable(text, MAX_TARGET_LENGTH)}")


def ensure_public_asn(number: int) -> int:
    if not 0 <= number <= MAX_ASN:
        raise InvalidTargetError(f"ASN fora da faixa de 32 bits (0 a {MAX_ASN}): {number}")
    reserved = special_range(number)
    if reserved is not None:
        raise InvalidTargetError(
            f"{format_asn(number)} é {reserved.purpose} ({reserved.reference}): não existe registro público"
        )
    return number


def ensure_public_address(address: IpAddress) -> str:
    if not address.is_global:
        raise InvalidTargetError(f"{address} não é roteável publicamente: não há ASN de origem para consultar")
    return str(address)


def _as_number(text: str) -> int | None:
    plain = ASPLAIN.fullmatch(text)
    if plain is not None:
        return int(plain.group(1))
    dotted = ASDOT.fullmatch(text)
    if dotted is None:
        return None
    high, low = int(dotted.group(1)), int(dotted.group(2))
    if high > ASDOT_PART_MAX or low > ASDOT_PART_MAX:
        raise InvalidTargetError(f"ASN em notação asdot com parte acima de {ASDOT_PART_MAX}: {text}")
    return high * ASDOT_BASE + low


def _as_address(text: str) -> IpAddress | None:
    try:
        return ipaddress.ip_address(text.strip("[]"))
    except ValueError:
        return None

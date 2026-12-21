from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass

from url_collector.domain.errors import InvalidInputError
from url_collector.domain.text import printable

MAX_HOST_LENGTH = 253
MAX_SHOWN_INPUT = 80
DOMAIN_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
HOST_LABEL = re.compile(r"[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?")
NUMERIC_LABEL = re.compile(r"[0-9]+")


def ascii_host(text: str) -> str | None:
    name = text.strip().rstrip(".").lower()
    if not name:
        return None
    if ":" in name:
        return _ipv6(name)
    encoded = _idna(name)
    if encoded is None or len(encoded) > MAX_HOST_LENGTH:
        return None
    if all(HOST_LABEL.fullmatch(label) for label in encoded.split(".")):
        return encoded
    return None


def is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False
    return True


def parse_domain(text: str) -> str:
    shown = printable(text.strip(), MAX_SHOWN_INPUT)
    name = text.strip().rstrip(".").lower()
    if "://" in name or "/" in name:
        raise InvalidInputError(f"Informe só o domínio, sem esquema nem caminho: {shown}")
    encoded = _idna(name) if name else None
    if encoded is None or len(encoded) > MAX_HOST_LENGTH or is_ip_literal(encoded):
        raise InvalidInputError(f"Domínio inválido: {shown}")
    labels = encoded.split(".")
    if len(labels) < 2 or not all(DOMAIN_LABEL.fullmatch(label) for label in labels):
        raise InvalidInputError(f"Domínio inválido (use algo como example.com): {shown}")
    if NUMERIC_LABEL.fullmatch(labels[-1]):
        raise InvalidInputError(f"Domínio inválido (o último rótulo é numérico): {shown}")
    return encoded


@dataclass(frozen=True, slots=True)
class DomainScope:
    domain: str
    include_subdomains: bool = False

    def contains(self, host: str) -> bool:
        if host == self.domain:
            return True
        return self.include_subdomains and host.endswith(f".{self.domain}")

    @property
    def label(self) -> str:
        return f"{self.domain} e subdomínios" if self.include_subdomains else f"somente {self.domain}"


def _idna(name: str) -> str | None:
    if name.isascii():
        return name
    try:
        return name.encode("idna").decode("ascii").lower()
    except UnicodeError:
        return None


def _ipv6(name: str) -> str | None:
    try:
        address = ipaddress.IPv6Address(name.strip("[]"))
    except ValueError:
        return None
    return f"[{address.compressed}]"

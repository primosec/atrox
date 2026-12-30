from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import urlsplit

from atrox_recon.domain.errors import InvalidTargetError
from atrox_recon.domain.text import printable

MAX_TARGET_LENGTH = 2_048
MAX_DOMAIN_LENGTH = 253
MIN_DOMAIN_LABELS = 2
ERROR_EXCERPT_LENGTH = 80
ALLOWED_URL_SCHEMES = frozenset({"http", "https"})
ALLOWED_URL_PORTS = frozenset({80, 443})
FORBIDDEN_HOST_CHARACTERS = frozenset("/?#@ \\:")
MULTI_LEVEL_SUFFIXES = frozenset(
    {
        "com.br",
        "net.br",
        "org.br",
        "gov.br",
        "edu.br",
        "mil.br",
        "art.br",
        "blog.br",
        "eco.br",
        "emp.br",
        "eng.br",
        "ind.br",
        "inf.br",
        "jus.br",
        "leg.br",
        "med.br",
        "mp.br",
        "adv.br",
        "app.br",
        "tec.br",
        "tv.br",
        "wiki.br",
        "srv.br",
        "log.br",
        "coop.br",
        "dev.br",
        "co.uk",
        "org.uk",
        "ac.uk",
        "gov.uk",
        "me.uk",
        "ltd.uk",
        "plc.uk",
        "net.uk",
        "nhs.uk",
        "sch.uk",
        "com.au",
        "net.au",
        "org.au",
        "edu.au",
        "gov.au",
        "asn.au",
        "id.au",
        "co.jp",
        "ne.jp",
        "or.jp",
        "ac.jp",
        "go.jp",
        "co.nz",
        "org.nz",
        "net.nz",
        "govt.nz",
        "ac.nz",
        "co.za",
        "org.za",
        "gov.za",
        "com.ar",
        "gob.ar",
        "org.ar",
        "com.mx",
        "gob.mx",
        "org.mx",
        "com.co",
        "com.pe",
        "com.uy",
        "com.py",
        "com.ve",
        "com.cn",
        "net.cn",
        "org.cn",
        "gov.cn",
        "co.in",
        "net.in",
        "org.in",
        "gov.in",
        "com.pt",
        "com.es",
        "com.tr",
        "gov.tr",
        "co.kr",
        "or.kr",
        "co.il",
        "com.sg",
        "com.hk",
        "com.tw",
    }
)
_LABEL_PATTERN = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_TOP_LEVEL_PATTERN = re.compile(r"[a-z]{2,63}|xn--[a-z0-9-]{1,59}")


class TargetKind(StrEnum):
    DOMAIN = "domain"
    IPV4 = "ipv4"
    IPV6 = "ipv6"

    @property
    def label(self) -> str:
        return _KIND_LABELS[self]


_KIND_LABELS: dict[TargetKind, str] = {
    TargetKind.DOMAIN: "domínio",
    TargetKind.IPV4: "endereço IPv4",
    TargetKind.IPV6: "endereço IPv6",
}


@dataclass(frozen=True, slots=True)
class Target:
    kind: TargetKind
    value: str
    display: str

    @property
    def is_domain(self) -> bool:
        return self.kind is TargetKind.DOMAIN

    @property
    def is_ip(self) -> bool:
        return not self.is_domain

    @property
    def url_host(self) -> str:
        if self.kind is TargetKind.IPV6:
            return f"[{self.value}]"
        return self.value


def parse_target(raw: str) -> Target:
    text = raw.strip()
    if not text:
        raise InvalidTargetError("Informe um domínio ou um endereço IP")
    if len(text) > MAX_TARGET_LENGTH or not text.isprintable():
        raise InvalidTargetError("Alvo inválido: texto longo demais ou com caracteres de controle")
    host = _extract_host(text)
    address = parse_ip_address(host)
    if address is not None:
        kind = TargetKind.IPV4 if address.version == 4 else TargetKind.IPV6
        return Target(kind, str(address), str(address))
    domain = normalize_domain(host)
    return Target(TargetKind.DOMAIN, domain, domain_to_unicode(domain))


def parse_ip_address(text: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(text)
    except ValueError:
        return None


def normalize_domain(raw: str) -> str:
    text = raw.strip()
    if text.endswith("."):
        text = text[:-1]
    if not text or "*" in text:
        raise InvalidTargetError(f"Domínio inválido: {printable(raw, ERROR_EXCERPT_LENGTH)}")
    try:
        ascii_name = text.encode("idna").decode("ascii").lower()
    except UnicodeError:
        raise InvalidTargetError(f"Domínio inválido: {printable(raw, ERROR_EXCERPT_LENGTH)}") from None
    labels = ascii_name.split(".")
    valid = (
        len(ascii_name) <= MAX_DOMAIN_LENGTH
        and len(labels) >= MIN_DOMAIN_LABELS
        and all(_LABEL_PATTERN.fullmatch(label) for label in labels)
        and _TOP_LEVEL_PATTERN.fullmatch(labels[-1]) is not None
    )
    if not valid:
        raise InvalidTargetError(f"Domínio inválido: {printable(raw, ERROR_EXCERPT_LENGTH)}")
    return ascii_name


def domain_to_unicode(domain: str) -> str:
    try:
        return domain.encode("ascii").decode("idna")
    except UnicodeError:
        return domain


def estimate_registrable_domain(domain: str) -> str:
    labels = domain.split(".")
    suffix_size = 2 if ".".join(labels[-2:]) in MULTI_LEVEL_SUFFIXES else 1
    keep = min(len(labels), suffix_size + 1)
    return ".".join(labels[-keep:])


def is_within_domain(name: str, domain: str) -> bool:
    return name == domain or name.endswith("." + domain)


def top_level_domain(domain: str) -> str:
    return domain.rsplit(".", 1)[-1]


def _extract_host(text: str) -> str:
    if "://" in text:
        return _host_from_url(text)
    if parse_ip_address(text) is not None:
        return text
    if FORBIDDEN_HOST_CHARACTERS.intersection(text):
        raise InvalidTargetError(
            f"Alvo inválido: {printable(text, ERROR_EXCERPT_LENGTH)}. "
            "Informe somente o domínio, o endereço IP ou uma URL http(s)"
        )
    return text


def _host_from_url(text: str) -> str:
    try:
        parts = urlsplit(text)
    except ValueError:
        raise InvalidTargetError(f"URL inválida: {printable(text, 120)}") from None
    if parts.scheme.lower() not in ALLOWED_URL_SCHEMES:
        raise InvalidTargetError("Somente URLs http ou https são aceitas")
    if parts.username is not None or parts.password is not None:
        raise InvalidTargetError("URLs com credenciais não são aceitas")
    try:
        port = parts.port
    except ValueError:
        raise InvalidTargetError("Porta inválida na URL") from None
    if port is not None and port not in ALLOWED_URL_PORTS:
        raise InvalidTargetError("Somente as portas padrão 80 e 443 são aceitas na URL")
    if not parts.hostname:
        raise InvalidTargetError("URL sem nome de host")
    return parts.hostname

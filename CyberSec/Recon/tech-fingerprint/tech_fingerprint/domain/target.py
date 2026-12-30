from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from tech_fingerprint.domain.errors import InvalidTargetError
from tech_fingerprint.domain.text import printable

DEFAULT_PORTS: dict[str, int] = {"http": 80, "https": 443}
DEFAULT_SCHEME = "https"
MAX_TARGET_LENGTH = 2_048
MAX_DOMAIN_LENGTH = 253
WWW_PREFIX = "www."
LABEL = re.compile(r"(?!-)[a-z0-9-]{1,63}(?<!-)")


@dataclass(frozen=True, slots=True)
class WebTarget:
    scheme: str
    host: str
    port: int
    path: str = "/"

    @property
    def authority(self) -> str:
        host = f"[{self.host}]" if ":" in self.host else self.host
        return host if self.port == DEFAULT_PORTS[self.scheme] else f"{host}:{self.port}"

    @property
    def url(self) -> str:
        return f"{self.scheme}://{self.authority}{self.path}"

    @property
    def site(self) -> str:
        return self.host.removeprefix(WWW_PREFIX)

    @property
    def uses_tls(self) -> bool:
        return self.scheme == "https"

    def same_site(self, other: WebTarget) -> bool:
        return self.site == other.site


def parse_target(raw: str) -> WebTarget:
    text = raw.strip()
    if not text:
        raise InvalidTargetError("Informe o alvo: uma URL http(s) ou um domínio")
    if len(text) > MAX_TARGET_LENGTH:
        raise InvalidTargetError(f"Alvo acima de {MAX_TARGET_LENGTH} caracteres")
    if any(character.isspace() or not character.isprintable() for character in text):
        raise InvalidTargetError(f"Alvo com espaços ou caracteres de controle: {printable(text, 120)}")
    if "://" not in text:
        text = f"{DEFAULT_SCHEME}://{text}"
    return parse_url(text)


def parse_url(url: str) -> WebTarget:
    try:
        parts = urlsplit(url)
    except ValueError:
        raise InvalidTargetError(f"URL inválida: {printable(url, 120)}") from None
    scheme = parts.scheme.lower()
    if scheme not in DEFAULT_PORTS:
        raise InvalidTargetError(f"Somente URLs http:// e https:// são aceitas: {printable(url, 120)}")
    if parts.username is not None or parts.password is not None:
        raise InvalidTargetError("URLs com usuário ou senha não são aceitas")
    if not parts.hostname:
        raise InvalidTargetError(f"URL sem host: {printable(url, 120)}")
    try:
        port = parts.port
    except ValueError:
        raise InvalidTargetError(f"Porta inválida na URL: {printable(url, 120)}") from None
    path = parts.path or "/"
    if not path.startswith("/"):
        path = f"/{path}"
    if parts.query:
        path = f"{path}?{parts.query}"
    return WebTarget(scheme, normalize_host(parts.hostname), port or DEFAULT_PORTS[scheme], path)


def normalize_host(hostname: str) -> str:
    try:
        return str(ipaddress.ip_address(hostname))
    except ValueError:
        pass
    name = hostname.rstrip(".").lower()
    try:
        encoded = name.encode("idna").decode("ascii")
    except UnicodeError:
        raise InvalidTargetError(f"Nome de host inválido: {printable(hostname, 120)}") from None
    if len(encoded) > MAX_DOMAIN_LENGTH or not all(LABEL.fullmatch(label) for label in encoded.split(".")):
        raise InvalidTargetError(f"Nome de host inválido: {printable(hostname, 120)}")
    return encoded

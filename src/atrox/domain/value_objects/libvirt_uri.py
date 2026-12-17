from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

from atrox.domain.errors import DomainValidationError

ALLOWED_SCHEMES = frozenset({"qemu", "qemu+ssh", "qemu+tls", "qemu+unix"})
FORBIDDEN_PARAMETERS = frozenset({"command", "netcat", "socket", "proxy"})


def validate_connection_uri(uri: str) -> str:
    if not uri or uri != uri.strip() or any(char.isspace() or ord(char) < 32 for char in uri):
        raise DomainValidationError("URI de conexão libvirt inválida")
    parts = urlsplit(uri)
    if parts.scheme not in ALLOWED_SCHEMES:
        raise DomainValidationError(f"Transporte libvirt não permitido: {parts.scheme or 'vazio'}")
    parameters = {name.lower() for name in parse_qs(parts.query, keep_blank_values=True)}
    if parameters & FORBIDDEN_PARAMETERS:
        raise DomainValidationError("A URI libvirt contém parâmetros que executam comandos externos")
    return uri

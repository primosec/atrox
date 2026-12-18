from __future__ import annotations

import socket

from port_inventory.domain.errors import ResolutionError


class SystemResolver:
    def resolve(self, hostname: str) -> tuple[str, ...]:
        try:
            entries = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
        except (OSError, UnicodeError) as error:
            detail = getattr(error, "strerror", None) or type(error).__name__
            raise ResolutionError(f"Não foi possível resolver {hostname}: {detail}") from None
        return tuple(dict.fromkeys(str(entry[4][0]).partition("%")[0] for entry in entries))

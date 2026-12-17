from __future__ import annotations

import ipaddress
from pathlib import Path

SYSTEM_RESOLV_CONF = Path("/etc/resolv.conf")
MAX_RESOLV_CONF_BYTES = 65_536
NAMESERVER_KEYWORD = "nameserver"


def read_system_resolver(path: Path = SYSTEM_RESOLV_CONF) -> str | None:
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_RESOLV_CONF_BYTES)
    except OSError:
        return None
    for line in raw.decode("utf-8", "replace").splitlines():
        fields = line.split()
        if len(fields) >= 2 and fields[0] == NAMESERVER_KEYWORD:
            try:
                return str(ipaddress.ip_address(fields[1]))
            except ValueError:
                continue
    return None

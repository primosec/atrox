from __future__ import annotations

import errno
import os
import socket

from port_inventory.domain.result import PortState, ProbeOutcome
from port_inventory.domain.text import printable

BANNER_BYTES = 256
BANNER_LENGTH = 160
CLOSED_ERRORS = frozenset({errno.ECONNREFUSED, errno.ECONNRESET})
UNREACHABLE_ERRORS = frozenset({errno.EHOSTUNREACH, errno.ENETUNREACH, errno.EHOSTDOWN, errno.ENETDOWN})


class TcpConnectProber:
    def probe(self, address: str, port: int, *, timeout: float, banner: bool) -> ProbeOutcome:
        family = socket.AF_INET6 if ":" in address else socket.AF_INET
        try:
            with socket.socket(family, socket.SOCK_STREAM) as connection:
                connection.settimeout(timeout)
                connection.connect((address, port))
                if _connected_to_itself(connection):
                    return ProbeOutcome(PortState.CLOSED)
                return ProbeOutcome(PortState.OPEN, banner=_read_banner(connection) if banner else "")
        except TimeoutError:
            return ProbeOutcome(PortState.FILTERED)
        except OSError as error:
            return _classify(error)


def _connected_to_itself(connection: socket.socket) -> bool:
    try:
        return bool(connection.getsockname()[:2] == connection.getpeername()[:2])
    except OSError:
        return False


def _read_banner(connection: socket.socket) -> str:
    try:
        data = connection.recv(BANNER_BYTES)
    except OSError:
        return ""
    first_line = data.decode("utf-8", errors="replace").strip().partition("\n")[0]
    return printable(first_line.strip(), BANNER_LENGTH)


def _classify(error: OSError) -> ProbeOutcome:
    if error.errno in CLOSED_ERRORS:
        return ProbeOutcome(PortState.CLOSED)
    if error.errno in UNREACHABLE_ERRORS:
        return ProbeOutcome(PortState.UNREACHABLE)
    detail = os.strerror(error.errno) if error.errno is not None else type(error).__name__
    return ProbeOutcome(PortState.ERROR, detail=f"Falha local ao conectar: {detail}")

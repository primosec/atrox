from __future__ import annotations

import errno
import os
import socket

from network_mapper.domain.result import ProbeOutcome, ProbeState

REFUSED_ERRORS = frozenset({errno.ECONNREFUSED, errno.ECONNRESET})
UNREACHABLE_ERRORS = frozenset({errno.EHOSTUNREACH, errno.ENETUNREACH, errno.EHOSTDOWN, errno.ENETDOWN})


class TcpConnectProber:
    def probe(self, address: str, port: int, *, timeout: float) -> ProbeOutcome:
        family = socket.AF_INET6 if ":" in address else socket.AF_INET
        try:
            with socket.socket(family, socket.SOCK_STREAM) as connection:
                connection.settimeout(timeout)
                connection.connect((address, port))
                if _connected_to_itself(connection):
                    return ProbeOutcome(ProbeState.REFUSED)
                return ProbeOutcome(ProbeState.OPEN)
        except TimeoutError:
            return ProbeOutcome(ProbeState.SILENT)
        except OSError as error:
            return _classify(error)


def _connected_to_itself(connection: socket.socket) -> bool:
    try:
        return bool(connection.getsockname()[:2] == connection.getpeername()[:2])
    except OSError:
        return False


def _classify(error: OSError) -> ProbeOutcome:
    if error.errno in REFUSED_ERRORS:
        return ProbeOutcome(ProbeState.REFUSED)
    if error.errno in UNREACHABLE_ERRORS:
        return ProbeOutcome(ProbeState.UNREACHABLE)
    detail = os.strerror(error.errno) if error.errno is not None else type(error).__name__
    return ProbeOutcome(ProbeState.ERROR, detail=f"Falha local ao conectar: {detail}")

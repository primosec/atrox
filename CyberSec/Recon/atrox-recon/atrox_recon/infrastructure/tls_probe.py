from __future__ import annotations

import socket
import ssl
from collections.abc import Callable
from dataclasses import dataclass

from atrox_recon.domain.errors import NetworkError, QueryTimeoutError, TlsProtocolError
from atrox_recon.domain.intel import TlsHandshake
from atrox_recon.infrastructure.x509_der import parse_certificate

PROTOCOL_MISMATCH_REASONS = frozenset(
    {"UNSUPPORTED_PROTOCOL", "TLSV1_ALERT_PROTOCOL_VERSION", "NO_PROTOCOLS_AVAILABLE"}
)


@dataclass(frozen=True, slots=True)
class TlsSession:
    certificate_der: bytes | None
    tls_version: str
    cipher: str
    peer_address: str


TlsConnector = Callable[[str, int, ssl.SSLContext, float], TlsSession]


def open_tls_session(host: str, port: int, context: ssl.SSLContext, timeout: float) -> TlsSession:
    with (
        socket.create_connection((host, port), timeout=timeout) as raw,
        context.wrap_socket(raw, server_hostname=host) as tls,
    ):
        cipher = tls.cipher()
        return TlsSession(
            certificate_der=tls.getpeercert(binary_form=True),
            tls_version=tls.version() or "",
            cipher=cipher[0] if cipher else "",
            peer_address=str(tls.getpeername()[0]),
        )


def verified_context() -> ssl.SSLContext:
    return ssl.create_default_context()


def inspection_context() -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


class SocketTlsProbe:
    def __init__(self, connector: TlsConnector = open_tls_session) -> None:
        self._connector = connector

    def handshake(self, host: str, port: int, *, verify: bool, timeout: float) -> TlsHandshake:
        context = verified_context() if verify else inspection_context()
        try:
            session = self._connector(host, port, context, timeout)
        except ssl.SSLCertVerificationError as error:
            return TlsHandshake(verified=False, verification_error=str(getattr(error, "verify_message", "") or error))
        except ssl.SSLError as error:
            if error.reason in PROTOCOL_MISMATCH_REASONS:
                raise TlsProtocolError(f"versões de TLS recusadas ({error.reason})") from None
            raise NetworkError(f"Falha no handshake TLS com {host}: {error.reason or type(error).__name__}") from None
        except TimeoutError:
            raise QueryTimeoutError(f"Tempo esgotado no handshake TLS com {host}:{port}") from None
        except OSError as error:
            raise NetworkError(
                f"Falha ao conectar em {host}:{port}: {error.strerror or type(error).__name__}"
            ) from None
        certificate = parse_certificate(session.certificate_der) if session.certificate_der else None
        return TlsHandshake(
            verified=verify,
            tls_version=session.tls_version,
            cipher=session.cipher,
            peer_address=session.peer_address,
            certificate=certificate,
        )

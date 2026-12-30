from __future__ import annotations

import http.client
import ssl
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import SplitResult, urlsplit

from atrox_recon.domain.errors import NetworkError, ProtocolError, QueryTimeoutError, ResponseTooLargeError
from atrox_recon.domain.text import printable

DEFAULT_PORTS: dict[str, int] = {"http": 80, "https": 443}
READ_CHUNK_SIZE = 65_536
MAX_HEADERS = 100
MAX_HEADER_NAME_LENGTH = 80
MAX_HEADER_VALUE_LENGTH = 1_024
MAX_REASON_LENGTH = 120


class ResponseLike(Protocol):
    @property
    def status(self) -> int: ...

    @property
    def reason(self) -> str: ...

    def getheaders(self) -> list[tuple[str, str]]: ...

    def read(self, amount: int | None = None, /) -> bytes: ...


class ConnectionLike(Protocol):
    def request(self, method: str, url: str, *, headers: Mapping[str, str]) -> None: ...

    def getresponse(self) -> ResponseLike: ...

    def close(self) -> None: ...


ConnectionFactory = Callable[[str, str, int, float], ConnectionLike]


@dataclass(frozen=True, slots=True)
class WebAddress:
    scheme: str
    host: str
    port: int
    path: str

    @property
    def url(self) -> str:
        host = f"[{self.host}]" if ":" in self.host else self.host
        default = DEFAULT_PORTS[self.scheme]
        authority = host if self.port == default else f"{host}:{self.port}"
        return f"{self.scheme}://{authority}{self.path}"


def open_connection(scheme: str, host: str, port: int, timeout: float) -> ConnectionLike:
    if scheme == "https":
        return http.client.HTTPSConnection(host, port, timeout=timeout, context=ssl.create_default_context())
    return http.client.HTTPConnection(host, port, timeout=timeout)


def parse_web_address(url: str, *, allowed_schemes: frozenset[str]) -> WebAddress:
    try:
        parts: SplitResult = urlsplit(url)
    except ValueError:
        raise ProtocolError(f"URL inválida: {printable(url, MAX_REASON_LENGTH)}") from None
    scheme = parts.scheme.lower()
    if scheme not in allowed_schemes or not parts.hostname:
        raise ProtocolError(f"URL não permitida: {printable(url, MAX_REASON_LENGTH)}")
    if parts.username is not None or parts.password is not None:
        raise ProtocolError("URLs com credenciais não são permitidas")
    try:
        port = parts.port or DEFAULT_PORTS[scheme]
    except ValueError:
        raise ProtocolError("Porta inválida na URL") from None
    path = parts.path or "/"
    if parts.query:
        path = f"{path}?{parts.query}"
    return WebAddress(scheme, parts.hostname, port, path)


def read_limited(response: ResponseLike, max_bytes: int, deadline: float, monotonic: Callable[[], float]) -> bytes:
    buffer = bytearray()
    while True:
        if monotonic() > deadline:
            raise QueryTimeoutError("Tempo esgotado ao receber a resposta")
        chunk = response.read(READ_CHUNK_SIZE)
        if not chunk:
            return bytes(buffer)
        buffer.extend(chunk)
        if len(buffer) > max_bytes:
            raise ResponseTooLargeError(f"Resposta acima do limite de {max_bytes} bytes")


def sanitize_headers(raw: list[tuple[str, str]]) -> tuple[tuple[str, str], ...]:
    return tuple(
        (printable(name.strip().lower(), MAX_HEADER_NAME_LENGTH), printable(value.strip(), MAX_HEADER_VALUE_LENGTH))
        for name, value in raw[:MAX_HEADERS]
    )


def sanitize_reason(reason: str) -> str:
    return printable(reason, MAX_REASON_LENGTH)


@contextmanager
def translated_errors(host: str) -> Iterator[None]:
    try:
        yield
    except ssl.SSLCertVerificationError as error:
        raise NetworkError(
            f"Certificado TLS de {host} inválido: {getattr(error, 'verify_message', '') or error}"
        ) from None
    except ssl.SSLError as error:
        raise NetworkError(f"Falha TLS com {host}: {error.reason or type(error).__name__}") from None
    except TimeoutError:
        raise QueryTimeoutError(f"Tempo esgotado na comunicação com {host}") from None
    except (OSError, http.client.HTTPException) as error:
        raise NetworkError(f"Falha de comunicação com {host}: {_reason(error)}") from None


def _reason(error: Exception) -> str:
    if isinstance(error, OSError) and error.strerror:
        return error.strerror
    return type(error).__name__

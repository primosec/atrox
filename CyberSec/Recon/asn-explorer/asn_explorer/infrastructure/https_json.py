from __future__ import annotations

import http.client
import json
import ssl
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urljoin, urlsplit

from asn_explorer.domain.errors import (
    NetworkError,
    ProtocolError,
    QueryTimeoutError,
    ResourceNotFoundError,
    ResponseTooLargeError,
)
from asn_explorer.domain.text import printable
from asn_explorer.infrastructure.json_payload import JsonDocument

HTTPS = "https"
HTTPS_PORT = 443
REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
NOT_FOUND = 404
TOO_MANY_REQUESTS = 429
SUCCESS_RANGE = range(200, 300)
READ_CHUNK_SIZE = 65_536
MAX_REDIRECTS = 3
MAX_URL_LENGTH = 120
MAX_LOCATION_LENGTH = 2_048


class ResponseLike(Protocol):
    @property
    def status(self) -> int: ...

    def getheaders(self) -> list[tuple[str, str]]: ...

    def read(self, amount: int | None = None, /) -> bytes: ...


class ConnectionLike(Protocol):
    def request(self, method: str, url: str, *, headers: Mapping[str, str]) -> None: ...

    def getresponse(self) -> ResponseLike: ...

    def close(self) -> None: ...


ConnectionFactory = Callable[[str, int, float], ConnectionLike]


@dataclass(frozen=True, slots=True)
class HttpsAddress:
    host: str
    port: int
    path: str


def open_tls_connection(host: str, port: int, timeout: float) -> ConnectionLike:
    return http.client.HTTPSConnection(host, port, timeout=timeout, context=ssl.create_default_context())


def parse_https_url(url: str) -> HttpsAddress:
    try:
        parts = urlsplit(url)
    except ValueError:
        raise ProtocolError(f"URL inválida: {printable(url, MAX_URL_LENGTH)}") from None
    if parts.scheme.lower() != HTTPS or not parts.hostname:
        raise ProtocolError(f"Somente URLs HTTPS são consultadas: {printable(url, MAX_URL_LENGTH)}")
    if parts.username is not None or parts.password is not None:
        raise ProtocolError("URLs com credenciais não são consultadas")
    try:
        port = parts.port or HTTPS_PORT
    except ValueError:
        raise ProtocolError(f"Porta inválida na URL: {printable(url, MAX_URL_LENGTH)}") from None
    path = parts.path or "/"
    if parts.query:
        path = f"{path}?{parts.query}"
    return HttpsAddress(parts.hostname.lower(), port, path)


class HttpsJsonFetcher:
    def __init__(
        self,
        *,
        user_agent: str,
        trusted_domains: frozenset[str] = frozenset(),
        connection_factory: ConnectionFactory = open_tls_connection,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._user_agent = user_agent
        self._trusted_domains = frozenset(domain.lower().strip(".") for domain in trusted_domains)
        self._connection_factory = connection_factory
        self._monotonic = monotonic

    def fetch_json(self, url: str, *, timeout: float, max_bytes: int, accept: str = "application/json") -> JsonDocument:
        deadline = self._monotonic() + timeout
        origin = parse_https_url(url).host
        current = url
        for _ in range(MAX_REDIRECTS + 1):
            address = parse_https_url(current)
            status, location, body = self._exchange(address, accept, deadline, max_bytes)
            if status in REDIRECT_STATUSES:
                current = self._redirect_target(current, location, origin)
                continue
            if status == NOT_FOUND:
                raise ResourceNotFoundError(f"{address.host} não tem registro para a consulta (HTTP 404)")
            if status == TOO_MANY_REQUESTS:
                raise NetworkError(f"{address.host} limitou a taxa de consultas (HTTP 429); tente mais tarde")
            if status not in SUCCESS_RANGE:
                raise NetworkError(f"{address.host} respondeu HTTP {status}")
            try:
                return JsonDocument(current, json.loads(body))
            except (ValueError, RecursionError):
                raise ProtocolError(f"Resposta JSON inválida de {address.host}") from None
        raise NetworkError(f"Mais de {MAX_REDIRECTS} redirecionamentos a partir de {printable(url, MAX_URL_LENGTH)}")

    def is_trusted(self, host: str) -> bool:
        name = host.lower().rstrip(".")
        return any(name == domain or name.endswith(f".{domain}") for domain in self._trusted_domains)

    def _redirect_target(self, current: str, location: str, origin: str) -> str:
        if not location:
            raise ProtocolError(f"Redirecionamento sem destino em {parse_https_url(current).host}")
        try:
            target = urljoin(current, location)
        except ValueError:
            raise ProtocolError(f"Redirecionamento inválido: {printable(location, MAX_URL_LENGTH)}") from None
        host = parse_https_url(target).host
        if host != origin and not self.is_trusted(host):
            raise ProtocolError(f"Redirecionamento para servidor fora da lista confiável não seguido: {host}")
        return target

    def _exchange(self, address: HttpsAddress, accept: str, deadline: float, max_bytes: int) -> tuple[int, str, bytes]:
        remaining = deadline - self._monotonic()
        if remaining <= 0:
            raise QueryTimeoutError(f"Tempo esgotado antes de consultar {address.host}")
        with translated_errors(address.host):
            connection = self._connection_factory(address.host, address.port, remaining)
            try:
                connection.request(
                    "GET",
                    address.path,
                    headers={"Accept": accept, "Accept-Encoding": "identity", "User-Agent": self._user_agent},
                )
                response = connection.getresponse()
                location = _location(response.getheaders())
                if response.status in REDIRECT_STATUSES:
                    return response.status, location, b""
                return response.status, location, read_limited(response, max_bytes, deadline, self._monotonic)
            finally:
                connection.close()


def _location(headers: list[tuple[str, str]]) -> str:
    value = next((value for name, value in headers if name.strip().lower() == "location"), "")
    return printable(value.strip(), MAX_LOCATION_LENGTH)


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


@contextmanager
def translated_errors(host: str) -> Iterator[None]:
    try:
        yield
    except ssl.SSLCertVerificationError as error:
        detail = getattr(error, "verify_message", "") or type(error).__name__
        raise NetworkError(f"Certificado TLS de {host} inválido: {detail}") from None
    except ssl.SSLError as error:
        detail = getattr(error, "reason", None) or type(error).__name__
        raise NetworkError(f"Falha TLS com {host}: {detail}") from None
    except TimeoutError:
        raise QueryTimeoutError(f"Tempo esgotado na comunicação com {host}") from None
    except (OSError, http.client.HTTPException) as error:
        detail = error.strerror if isinstance(error, OSError) and error.strerror else type(error).__name__
        raise NetworkError(f"Falha de comunicação com {host}: {detail}") from None

from __future__ import annotations

import http.client
import re
import ssl
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urljoin, urlsplit

from url_collector.domain.errors import NetworkError, ProtocolError, QueryTimeoutError
from url_collector.domain.text import printable

HTTPS = "https"
HTTPS_PORT = 443
REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
TOO_MANY_REQUESTS = 429
SUCCESS_RANGE = range(200, 300)
READ_CHUNK_SIZE = 65_536
MAX_REDIRECTS = 3
MAX_URL_LENGTH = 120
MAX_LOCATION_LENGTH = 2_048
ERROR_SNIPPET_BYTES = 2_048
ERROR_DETAIL_LENGTH = 160
MARKUP = re.compile(r"<[^>]*>")
TITLE = re.compile(r"<title[^>]*>(.*?)</title", re.IGNORECASE | re.DOTALL)
HIDDEN_BLOCKS = re.compile(r"<(style|script)[^>]*>.*?</\1\s*>", re.IGNORECASE | re.DOTALL)
SPACES = re.compile(r"\s+")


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


@dataclass(frozen=True, slots=True)
class TextDocument:
    url: str
    body: bytes
    truncated: bool = False

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")


class TextFetcher(Protocol):
    def fetch_text(self, url: str, *, timeout: float, max_bytes: int) -> TextDocument: ...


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


class HttpsTextFetcher:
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

    def fetch_text(self, url: str, *, timeout: float, max_bytes: int) -> TextDocument:
        deadline = self._monotonic() + timeout
        origin = parse_https_url(url).host
        current = url
        for _ in range(MAX_REDIRECTS + 1):
            address = parse_https_url(current)
            status, location, body, truncated = self._exchange(address, deadline, max_bytes)
            if status in REDIRECT_STATUSES:
                current = self._redirect_target(current, location, origin)
                continue
            if status == TOO_MANY_REQUESTS:
                raise NetworkError(f"{address.host} limitou a taxa de consultas (HTTP 429); tente mais tarde")
            if status not in SUCCESS_RANGE:
                detail = error_detail(body)
                raise NetworkError(f"{address.host} respondeu HTTP {status}" + (f": {detail}" if detail else ""))
            return TextDocument(current, body, truncated)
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

    def _exchange(self, address: HttpsAddress, deadline: float, max_bytes: int) -> tuple[int, str, bytes, bool]:
        remaining = deadline - self._monotonic()
        if remaining <= 0:
            raise QueryTimeoutError(f"Tempo esgotado antes de consultar {address.host}")
        with translated_errors(address.host):
            connection = self._connection_factory(address.host, address.port, remaining)
            try:
                connection.request(
                    "GET",
                    address.path,
                    headers={"Accept": "text/plain", "Accept-Encoding": "identity", "User-Agent": self._user_agent},
                )
                response = connection.getresponse()
                location = _location(response.getheaders())
                if response.status in REDIRECT_STATUSES:
                    return response.status, location, b"", False
                limit = max_bytes if response.status in SUCCESS_RANGE else ERROR_SNIPPET_BYTES
                body, truncated = read_limited(response, limit, deadline, self._monotonic)
                return response.status, location, body, truncated
            finally:
                connection.close()


def error_detail(body: bytes) -> str:
    text = body.decode("utf-8", errors="replace")
    title = TITLE.search(text)
    visible = title.group(1) if title else MARKUP.sub(" ", HIDDEN_BLOCKS.sub(" ", text))
    return printable(SPACES.sub(" ", visible).strip(), ERROR_DETAIL_LENGTH)


def _location(headers: list[tuple[str, str]]) -> str:
    value = next((value for name, value in headers if name.strip().lower() == "location"), "")
    return printable(value.strip(), MAX_LOCATION_LENGTH)


def read_limited(
    response: ResponseLike, max_bytes: int, deadline: float, monotonic: Callable[[], float]
) -> tuple[bytes, bool]:
    buffer = bytearray()
    while True:
        if monotonic() > deadline:
            raise QueryTimeoutError("Tempo esgotado ao receber a resposta")
        chunk = response.read(min(READ_CHUNK_SIZE, max_bytes + 1 - len(buffer)))
        if not chunk:
            return bytes(buffer), False
        buffer.extend(chunk)
        if len(buffer) > max_bytes:
            return bytes(buffer[:max_bytes]), True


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

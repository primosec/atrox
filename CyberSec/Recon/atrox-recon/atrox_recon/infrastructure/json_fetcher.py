from __future__ import annotations

import json
import time
from collections.abc import Callable
from urllib.parse import urljoin

from atrox_recon.domain.errors import NetworkError, ProtocolError, QueryTimeoutError, ResourceNotFoundError
from atrox_recon.infrastructure.http_transport import (
    ConnectionFactory,
    WebAddress,
    open_connection,
    parse_web_address,
    read_limited,
    sanitize_headers,
    translated_errors,
)

HTTPS_ONLY = frozenset({"https"})
REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
NOT_FOUND = 404
TOO_MANY_REQUESTS = 429
ACCEPT = "application/rdap+json, application/json;q=0.9"
SUCCESS_RANGE = range(200, 300)


class HttpsJsonFetcher:
    def __init__(
        self,
        *,
        user_agent: str,
        max_redirects: int = 3,
        connection_factory: ConnectionFactory = open_connection,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._user_agent = user_agent
        self._max_redirects = max_redirects
        self._connection_factory = connection_factory
        self._monotonic = monotonic

    def fetch_json(self, url: str, *, timeout: float, max_bytes: int) -> object:
        deadline = self._monotonic() + timeout
        current = url
        for _ in range(self._max_redirects + 1):
            address = parse_web_address(current, allowed_schemes=HTTPS_ONLY)
            status, location, body = self._exchange(address, deadline, max_bytes)
            if status in REDIRECT_STATUSES:
                if not location:
                    raise ProtocolError(f"Redirecionamento sem destino em {address.host}")
                current = _redirect_url(current, location)
                continue
            if status == NOT_FOUND:
                raise ResourceNotFoundError(f"Recurso não encontrado em {address.host}")
            if status == TOO_MANY_REQUESTS:
                raise NetworkError(f"{address.host} limitou a taxa de consultas (HTTP 429)")
            if status not in SUCCESS_RANGE:
                raise NetworkError(f"{address.host} respondeu HTTP {status}")
            try:
                return json.loads(body)
            except (ValueError, RecursionError):
                raise ProtocolError(f"Resposta JSON inválida de {address.host}") from None
        raise NetworkError(f"Mais de {self._max_redirects} redirecionamentos a partir de {url}")

    def _exchange(self, address: WebAddress, deadline: float, max_bytes: int) -> tuple[int, str, bytes]:
        remaining = deadline - self._monotonic()
        if remaining <= 0:
            raise QueryTimeoutError(f"Tempo esgotado antes de consultar {address.host}")
        with translated_errors(address.host):
            connection = self._connection_factory(address.scheme, address.host, address.port, remaining)
            try:
                connection.request(
                    "GET",
                    address.path,
                    headers={"Accept": ACCEPT, "User-Agent": self._user_agent},
                )
                response = connection.getresponse()
                headers = dict(sanitize_headers(response.getheaders()))
                body = read_limited(response, max_bytes, deadline, self._monotonic)
                return response.status, headers.get("location", ""), body
            finally:
                connection.close()


def _redirect_url(current: str, location: str) -> str:
    try:
        return urljoin(current, location)
    except ValueError:
        raise ProtocolError("Redirecionamento com destino inválido não seguido") from None

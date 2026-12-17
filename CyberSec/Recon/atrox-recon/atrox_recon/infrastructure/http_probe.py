from __future__ import annotations

from atrox_recon.domain.intel import HttpResponseInfo
from atrox_recon.infrastructure.http_transport import (
    ConnectionFactory,
    WebAddress,
    open_connection,
    parse_web_address,
    sanitize_headers,
    sanitize_reason,
    translated_errors,
)

WEB_SCHEMES = frozenset({"http", "https"})
HEAD_REJECTED = frozenset({405, 501})


class HttpHeaderProbe:
    def __init__(
        self,
        *,
        user_agent: str,
        max_body_bytes: int,
        connection_factory: ConnectionFactory = open_connection,
    ) -> None:
        self._user_agent = user_agent
        self._max_body_bytes = max_body_bytes
        self._connection_factory = connection_factory

    def fetch_headers(self, url: str, *, timeout: float) -> HttpResponseInfo:
        address = parse_web_address(url, allowed_schemes=WEB_SCHEMES)
        response = self._request("HEAD", address, timeout)
        if response.status in HEAD_REJECTED:
            return self._request("GET", address, timeout)
        return response

    def _request(self, method: str, address: WebAddress, timeout: float) -> HttpResponseInfo:
        with translated_errors(address.host):
            connection = self._connection_factory(address.scheme, address.host, address.port, timeout)
            try:
                connection.request(method, address.path, headers={"User-Agent": self._user_agent, "Accept": "*/*"})
                response = connection.getresponse()
                if method == "GET" and self._max_body_bytes:
                    response.read(self._max_body_bytes)
                return HttpResponseInfo(
                    url=address.url,
                    method=method,
                    status=response.status,
                    reason=sanitize_reason(response.reason),
                    headers=sanitize_headers(response.getheaders()),
                )
            finally:
                connection.close()

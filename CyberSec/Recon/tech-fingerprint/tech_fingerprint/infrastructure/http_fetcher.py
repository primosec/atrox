from __future__ import annotations

import codecs
import http.client
import re
import ssl
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urljoin

from tech_fingerprint import USER_AGENT
from tech_fingerprint.application.options import FingerprintOptions
from tech_fingerprint.domain.errors import (
    InvalidTargetError,
    NetworkError,
    RequestTimeoutError,
    TlsVerificationError,
)
from tech_fingerprint.domain.page import Page, Redirect
from tech_fingerprint.domain.target import WebTarget, parse_url
from tech_fingerprint.domain.text import printable

REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
READ_CHUNK_SIZE = 65_536
MAX_HEADERS = 100
MAX_HEADER_NAME_LENGTH = 80
MAX_HEADER_VALUE_LENGTH = 1_024
MAX_REASON_LENGTH = 120
MAX_LOCATION_LENGTH = 2_048
CHARSET_SNIFF_BYTES = 4_096
DEFAULT_CHARSET = "utf-8"
HEADER_CHARSET = re.compile(r"charset\s*=\s*[\"']?([\w.:-]+)", re.IGNORECASE)
META_CHARSET = re.compile(rb"<meta[^>]{0,200}?charset\s*=\s*[\"']?([\w.:-]+)", re.IGNORECASE)
REQUEST_HEADERS: Mapping[str, str] = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
    "Accept-Encoding": "identity",
    "Connection": "close",
}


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


ConnectionFactory = Callable[[WebTarget, float, bool], ConnectionLike]


@dataclass(frozen=True, slots=True)
class RawResponse:
    status: int
    reason: str
    headers: tuple[tuple[str, str], ...]
    body: bytes
    truncated_reason: str = ""

    def header(self, name: str) -> str | None:
        return next((value for key, value in self.headers if key == name), None)


def open_connection(target: WebTarget, timeout: float, verify_tls: bool) -> ConnectionLike:
    if target.uses_tls:
        return http.client.HTTPSConnection(target.host, target.port, timeout=timeout, context=tls_context(verify_tls))
    return http.client.HTTPConnection(target.host, target.port, timeout=timeout)


def tls_context(verify: bool) -> ssl.SSLContext:
    context = ssl.create_default_context()
    if not verify:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    return context


class HttpPageFetcher:
    def __init__(
        self,
        connection_factory: ConnectionFactory = open_connection,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._connect = connection_factory
        self._monotonic = monotonic

    def fetch(self, target: WebTarget, options: FingerprintOptions) -> Page:
        current = target
        redirects: list[Redirect] = []
        notes: list[str] = []
        response = self._request(current, options)
        while response.status in REDIRECT_STATUSES and response.header("location"):
            location = printable(response.header("location") or "", MAX_LOCATION_LENGTH)
            if len(redirects) >= options.max_redirects:
                notes.append(
                    f"Limite de {options.max_redirects} redirecionamento(s) atingido; "
                    f"o redirecionamento para {location} não foi seguido"
                )
                break
            following = redirect_target(current, location)
            if following is None or not target.same_site(following):
                notes.append(f"Redirecionamento para {location} não foi seguido: fora do site do alvo")
                break
            redirects.append(Redirect(response.status, current.url, following.url))
            if current.uses_tls and not following.uses_tls:
                notes.append(f"Redirecionamento de HTTPS para HTTP: {following.url} é servido sem criptografia")
            current = following
            response = self._request(current, options)
        return build_page(
            target,
            current,
            response,
            redirects=tuple(redirects),
            notes=tuple(notes),
            verify_tls=options.verify_tls,
        )

    def _request(self, target: WebTarget, options: FingerprintOptions) -> RawResponse:
        deadline = self._monotonic() + options.timeout
        connection = self._connect(target, options.timeout, options.verify_tls)
        try:
            with translated_errors(target.host):
                connection.request("GET", target.path, headers=REQUEST_HEADERS)
                response = connection.getresponse()
                body, truncated_reason = read_up_to(response, options.max_bytes, deadline, self._monotonic)
                return RawResponse(
                    response.status,
                    printable(response.reason or "", MAX_REASON_LENGTH),
                    sanitize_headers(response.getheaders()),
                    body,
                    truncated_reason,
                )
        finally:
            connection.close()


def redirect_target(current: WebTarget, location: str) -> WebTarget | None:
    try:
        return parse_url(urljoin(current.url, location))
    except (InvalidTargetError, ValueError):
        return None


def read_up_to(
    response: ResponseLike, max_bytes: int, deadline: float, monotonic: Callable[[], float]
) -> tuple[bytes, str]:
    buffer = bytearray()
    while len(buffer) < max_bytes:
        if monotonic() > deadline:
            return bytes(buffer), "tempo esgotado durante a leitura"
        chunk = response.read(min(READ_CHUNK_SIZE, max_bytes - len(buffer)))
        if not chunk:
            return bytes(buffer), ""
        buffer.extend(chunk)
    if response.read(1):
        return bytes(buffer), f"limite de {max_bytes // 1024} KiB"
    return bytes(buffer), ""


def sanitize_headers(raw: list[tuple[str, str]]) -> tuple[tuple[str, str], ...]:
    return tuple(
        (printable(name.strip().lower(), MAX_HEADER_NAME_LENGTH), printable(value.strip(), MAX_HEADER_VALUE_LENGTH))
        for name, value in raw[:MAX_HEADERS]
    )


def build_page(
    requested: WebTarget,
    final: WebTarget,
    response: RawResponse,
    *,
    redirects: tuple[Redirect, ...],
    notes: tuple[str, ...],
    verify_tls: bool,
) -> Page:
    content_type = response.header("content-type") or ""
    extra_notes = list(notes)
    if response.truncated_reason:
        extra_notes.append(f"Corpo analisado parcialmente: {response.truncated_reason}")
    if final.uses_tls and not verify_tls:
        extra_notes.append("Certificado TLS não validado (--tls-no-verify)")
    return Page(
        requested_url=requested.url,
        final_url=final.url,
        status=response.status,
        reason=response.reason,
        headers=response.headers,
        body=decode_body(response.body, content_type),
        body_bytes=len(response.body),
        content_type=printable(content_type, 120),
        tls_verified=verify_tls if final.uses_tls else None,
        truncated=bool(response.truncated_reason),
        redirects=redirects,
        notes=tuple(extra_notes),
    )


def decode_body(body: bytes, content_type: str) -> str:
    return body.decode(detect_charset(body, content_type), errors="replace")


def detect_charset(body: bytes, content_type: str) -> str:
    declared = HEADER_CHARSET.search(content_type)
    candidate = declared.group(1) if declared else None
    if candidate is None:
        sniffed = META_CHARSET.search(body[:CHARSET_SNIFF_BYTES])
        candidate = sniffed.group(1).decode("ascii", errors="ignore") if sniffed else None
    if not candidate:
        return DEFAULT_CHARSET
    try:
        return codecs.lookup(candidate).name
    except LookupError:
        return DEFAULT_CHARSET


@contextmanager
def translated_errors(host: str) -> Iterator[None]:
    try:
        yield
    except ssl.SSLCertVerificationError as error:
        detail = getattr(error, "verify_message", "") or str(error)
        raise TlsVerificationError(
            f"Certificado TLS de {host} inválido: {detail}. Em laboratório próprio, use --tls-no-verify"
        ) from None
    except ssl.SSLError as error:
        raise NetworkError(f"Falha TLS com {host}: {getattr(error, 'reason', None) or type(error).__name__}") from None
    except TimeoutError:
        raise RequestTimeoutError(f"Tempo esgotado na comunicação com {host}") from None
    except (OSError, http.client.HTTPException) as error:
        reason = error.strerror if isinstance(error, OSError) and error.strerror else type(error).__name__
        raise NetworkError(f"Falha de comunicação com {host}: {reason}") from None

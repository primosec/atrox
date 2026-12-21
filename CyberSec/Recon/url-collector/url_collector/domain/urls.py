from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from urllib.parse import quote, unquote_plus, urlsplit

from url_collector.domain.hosts import ascii_host
from url_collector.domain.sensitivity import MASK, is_sensitive_name, looks_like_secret
from url_collector.domain.text import printable

MAX_URL_LENGTH = 2_048
MAX_PARAMETER_NAME_LENGTH = 64
MAX_PARAMETERS_PER_URL = 100
ALLOWED_SCHEMES = frozenset({"http", "https"})
DEFAULT_PORTS = {"http": 80, "https": 443}
PATH_SAFE = "/:@!$&'()*+,;=%"
QUERY_SAFE = "/:@!$'()*+,;=%?"


class Rejection(Enum):
    SCHEME = "scheme"
    INVALID = "invalid"
    TOO_LONG = "too_long"


@dataclass(frozen=True, slots=True)
class QueryParameter:
    name: str
    sensitive: bool = False


@dataclass(frozen=True, slots=True)
class CollectedUrl:
    url: str
    host: str
    authority: str
    path: str
    parameters: tuple[QueryParameter, ...] = ()
    had_credentials: bool = False

    @property
    def masked(self) -> bool:
        return any(parameter.sensitive for parameter in self.parameters)


def normalize_url(text: str) -> CollectedUrl | Rejection:
    candidate = text.strip()
    if len(candidate) > MAX_URL_LENGTH:
        return Rejection.TOO_LONG
    try:
        parts = urlsplit(candidate)
        port = parts.port
    except ValueError:
        return Rejection.INVALID
    scheme = parts.scheme.lower()
    if not scheme:
        return Rejection.INVALID
    if scheme not in ALLOWED_SCHEMES:
        return Rejection.SCHEME
    host = ascii_host(parts.hostname or "")
    if host is None:
        return Rejection.INVALID
    authority = host if port is None or port == DEFAULT_PORTS[scheme] else f"{host}:{port}"
    path = quote(parts.path or "/", safe=PATH_SAFE)
    if not path.startswith("/"):
        path = f"/{path}"
    query, parameters = mask_query(parts.query)
    url = f"{scheme}://{authority}{path}" + (f"?{query}" if query else "")
    if len(url) > MAX_URL_LENGTH:
        return Rejection.TOO_LONG
    return CollectedUrl(
        url=url,
        host=host,
        authority=authority,
        path=path,
        parameters=parameters,
        had_credentials=parts.username is not None or parts.password is not None,
    )


def mask_query(query: str) -> tuple[str, tuple[QueryParameter, ...]]:
    pieces: list[str] = []
    found: dict[str, QueryParameter] = {}
    for piece in query.split("&"):
        if not piece:
            continue
        raw_name, separator, raw_value = piece.partition("=")
        name = unquote_plus(raw_name)
        sensitive = is_sensitive_name(name) or looks_like_secret(unquote_plus(raw_value))
        value = MASK if sensitive and raw_value else quote(raw_value, safe=QUERY_SAFE)
        pieces.append(quote(raw_name, safe=QUERY_SAFE) + separator + value)
        shown = printable(name, MAX_PARAMETER_NAME_LENGTH)
        if shown and len(found) < MAX_PARAMETERS_PER_URL:
            previous = found.get(shown)
            found[shown] = QueryParameter(shown, sensitive or (previous is not None and previous.sensitive))
    return "&".join(pieces), tuple(found.values())

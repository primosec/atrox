from __future__ import annotations

from urllib.parse import urlsplit


def host_of(url: str) -> str:
    try:
        return urlsplit(url).hostname or ""
    except ValueError:
        return ""


def is_plain_http(url: str) -> bool:
    return url.lower().startswith("http://")

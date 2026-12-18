from __future__ import annotations

from dataclasses import dataclass

SET_COOKIE = "set-cookie"
MAX_COOKIE_NAME_LENGTH = 128


@dataclass(frozen=True, slots=True)
class Redirect:
    status: int
    source: str
    location: str


@dataclass(frozen=True, slots=True)
class Page:
    requested_url: str
    final_url: str
    status: int
    reason: str
    headers: tuple[tuple[str, str], ...]
    body: str
    body_bytes: int
    content_type: str
    tls_verified: bool | None
    truncated: bool = False
    redirects: tuple[Redirect, ...] = ()
    notes: tuple[str, ...] = ()

    def header_values(self, name: str) -> tuple[str, ...]:
        wanted = name.lower()
        return tuple(value for key, value in self.headers if key == wanted)

    def header(self, name: str) -> str | None:
        values = self.header_values(name)
        return values[0] if values else None

    @property
    def cookie_names(self) -> tuple[str, ...]:
        names = (cookie.split("=", 1)[0].strip() for cookie in self.header_values(SET_COOKIE))
        return tuple(dict.fromkeys(name[:MAX_COOKIE_NAME_LENGTH] for name in names if name))

    @property
    def is_html(self) -> bool:
        media_type = self.content_type.split(";", 1)[0].strip().lower()
        return media_type in {"", "text/html", "application/xhtml+xml"}

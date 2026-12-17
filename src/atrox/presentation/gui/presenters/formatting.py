from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime

from atrox.domain.value_objects import ContentHash

NEVER = "Nunca"
NOT_INFORMED = "Não informado"
_BYTE_UNITS: tuple[str, ...] = ("B", "KiB", "MiB", "GiB", "TiB")


def format_datetime(value: datetime | None, empty: str = NEVER) -> str:
    if value is None:
        return empty
    return value.astimezone().strftime("%d/%m/%Y %H:%M:%S")


def timestamp_key(value: datetime | None) -> float:
    return value.timestamp() if value is not None else 0.0


def format_bytes(size: int) -> str:
    amount = float(size)
    for unit in _BYTE_UNITS:
        if amount < 1_024 or unit == _BYTE_UNITS[-1]:
            return f"{amount:.0f} {unit}" if unit == "B" else f"{amount:.1f} {unit}"
        amount /= 1_024
    return f"{size} B"


def format_duration(seconds: float | None) -> str:
    if seconds is None:
        return ""
    total = round(seconds)
    hours, remainder = divmod(total, 3_600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}h {minutes:02d}min {secs:02d}s"
    if minutes:
        return f"{minutes}min {secs:02d}s"
    return f"{seconds:.1f}s"


def format_countdown(seconds: int) -> str:
    minutes, secs = divmod(max(seconds, 0), 60)
    return f"{minutes:02d}:{secs:02d}"


def format_hash(value: ContentHash | None) -> str:
    return str(value) if value is not None else "Não calculado"


def format_tags(tags: Iterable[str]) -> str:
    return ", ".join(sorted(tags))


def parse_tags(text: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in text.replace(";", ",").split(",") if part.strip())


def format_details(details: Mapping[str, str]) -> str:
    return "; ".join(f"{key}={value}" for key, value in sorted(details.items()))


def text_or(value: str, fallback: str = NOT_INFORMED) -> str:
    return value if value.strip() else fallback

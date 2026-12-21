from __future__ import annotations

from datetime import UTC, datetime, timedelta

FUTURE_TOLERANCE = timedelta(days=1)


def parse_timestamp(value: str) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def is_stale(collected_at: datetime | None, now: datetime, max_age_days: int) -> bool:
    if collected_at is None:
        return False
    return now - collected_at > timedelta(days=max_age_days)


def is_future(collected_at: datetime | None, now: datetime) -> bool:
    return collected_at is not None and collected_at - now > FUTURE_TOLERANCE

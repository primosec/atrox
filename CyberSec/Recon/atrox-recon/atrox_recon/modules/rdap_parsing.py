from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime

from atrox_recon.domain.text import printable

MAX_TEXT_LENGTH = 256
MAX_ITEMS = 50
MAX_ENTITY_DEPTH = 3
VCARD_INDEX = 1
VCARD_FIELD_SIZE = 4
REDACTION_MARKERS = ("redacted", "privacy", "data protected", "not disclosed", "withheld")


def as_mapping(value: object) -> Mapping[str, object]:
    if isinstance(value, dict):
        return {str(key): item for key, item in value.items()}
    return {}


def as_list(value: object) -> list[object]:
    if isinstance(value, list):
        return value[:MAX_ITEMS]
    return []


def as_text(value: object) -> str:
    if isinstance(value, str):
        return printable(value.strip(), MAX_TEXT_LENGTH)
    return ""


def entities_with_role(payload: Mapping[str, object], role: str, depth: int = 0) -> list[Mapping[str, object]]:
    if depth > MAX_ENTITY_DEPTH:
        return []
    found: list[Mapping[str, object]] = []
    for item in as_list(payload.get("entities")):
        entity = as_mapping(item)
        roles = {as_text(value).lower() for value in as_list(entity.get("roles"))}
        if role in roles:
            found.append(entity)
        found.extend(entities_with_role(entity, role, depth + 1))
    return found


def vcard_field(entity: Mapping[str, object], field: str) -> str:
    card = as_list(entity.get("vcardArray"))
    if len(card) <= VCARD_INDEX:
        return ""
    for item in as_list(card[VCARD_INDEX]):
        parts = as_list(item)
        if len(parts) >= VCARD_FIELD_SIZE and as_text(parts[0]).lower() == field:
            value = parts[VCARD_FIELD_SIZE - 1]
            if isinstance(value, list):
                return " ".join(text for text in (as_text(part) for part in value) if text)
            return as_text(value)
    return ""


def entity_name(entity: Mapping[str, object]) -> str:
    return vcard_field(entity, "org") or vcard_field(entity, "fn")


def event_date(payload: Mapping[str, object], action: str) -> datetime | None:
    for item in as_list(payload.get("events")):
        event = as_mapping(item)
        if as_text(event.get("eventAction")).lower() == action:
            return parse_timestamp(as_text(event.get("eventDate")))
    return None


def parse_timestamp(text: str) -> datetime | None:
    if not text:
        return None
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        return moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC)


def is_redacted(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in REDACTION_MARKERS)


def text_list(values: object) -> tuple[str, ...]:
    return tuple(text for text in (as_text(value) for value in as_list(values)) if text)

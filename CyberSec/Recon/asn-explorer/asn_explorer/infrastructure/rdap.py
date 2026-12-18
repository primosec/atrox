from __future__ import annotations

import re
from collections import deque
from collections.abc import Mapping
from datetime import UTC, datetime
from urllib.parse import urlsplit

from asn_explorer.domain.asn import format_asn
from asn_explorer.domain.errors import ProtocolError, ResourceNotFoundError
from asn_explorer.domain.registry import RegistryRecord
from asn_explorer.infrastructure.json_payload import JsonFetcher, as_int, as_list, as_mapping, as_text

IANA_ASN_DIRECTORY = "https://data.iana.org/rdap/asn.json"
RDAP_ACCEPT = "application/rdap+json, application/json;q=0.9"
DIRECTORY_MAX_BYTES = 1_048_576
AUTNUM_MAX_BYTES = 1_048_576
SERVICE_FIELDS = 2
MAX_SERVICES = 200
MAX_RANGES = 5_000
MAX_ENTITY_DEPTH = 3
MAX_ENTITIES = 100
MAX_ABUSE_EMAILS = 5
MAX_DESCRIPTION_LINES = 5
MAX_DESCRIPTION_LENGTH = 300
VCARD_INDEX = 1
VCARD_FIELD_SIZE = 4
HTTPS_PREFIX = "https://"
RANGE = re.compile(r"(\d{1,10})(?:-(\d{1,10}))?")
EMAIL = re.compile(r"[^@\s<>\"']{1,64}@[A-Za-z0-9.-]{1,253}\.[A-Za-z]{2,63}")
REGISTRIES = {
    "rdap.arin.net": "ARIN",
    "rdap.db.ripe.net": "RIPE NCC",
    "rdap.apnic.net": "APNIC",
    "rdap.lacnic.net": "LACNIC",
    "rdap.afrinic.net": "AFRINIC",
    "rdap.registro.br": "NIC.br (registro nacional, via LACNIC)",
}
APNIC_NIR_SUFFIX = ".rdap.apnic.net"
TRUSTED_REGISTRY_DOMAINS = frozenset(
    {"iana.org", "arin.net", "ripe.net", "apnic.net", "lacnic.net", "afrinic.net", "registro.br"}
)

Service = tuple[tuple[tuple[int, int], ...], tuple[str, ...]]


class IanaRdapRegistry:
    def __init__(self, fetcher: JsonFetcher, *, directory_url: str = IANA_ASN_DIRECTORY) -> None:
        self._fetcher = fetcher
        self._directory_url = directory_url
        self._services: tuple[Service, ...] | None = None

    @property
    def directory_url(self) -> str:
        return self._directory_url

    def autnum(self, asn: int, *, timeout: float) -> RegistryRecord:
        base = rdap_base_for(self._directory(timeout), asn)
        if base is None:
            raise ResourceNotFoundError(f"A IANA não indica servidor RDAP para {format_asn(asn)}")
        document = self._fetcher.fetch_json(
            f"{base}autnum/{asn}", timeout=timeout, max_bytes=AUTNUM_MAX_BYTES, accept=RDAP_ACCEPT
        )
        return parse_autnum(document.payload, asn, document.url)

    def _directory(self, timeout: float) -> tuple[Service, ...]:
        if self._services is None:
            document = self._fetcher.fetch_json(
                self._directory_url, timeout=timeout, max_bytes=DIRECTORY_MAX_BYTES, accept="application/json"
            )
            self._services = parse_directory(document.payload)
        return self._services


def parse_directory(payload: object) -> tuple[Service, ...]:
    document = as_mapping(payload)
    entries = document.get("services")
    if not isinstance(entries, list):
        raise ProtocolError("Diretório RDAP de ASN da IANA em formato inesperado")
    services: list[Service] = []
    for entry in as_list(entries, MAX_SERVICES):
        parts = as_list(entry)
        if len(parts) < SERVICE_FIELDS:
            continue
        ranges = tuple(parsed for parsed in (_range(item) for item in as_list(parts[0], MAX_RANGES)) if parsed)
        urls = tuple(url for url in (as_text(item) for item in as_list(parts[1])) if url)
        if ranges and urls:
            services.append((ranges, urls))
    if not services:
        raise ProtocolError("Diretório RDAP de ASN da IANA sem serviços válidos")
    return tuple(services)


def rdap_base_for(services: tuple[Service, ...], asn: int) -> str | None:
    for ranges, urls in services:
        if any(first <= asn <= last for first, last in ranges):
            base = next((url for url in urls if url.lower().startswith(HTTPS_PREFIX)), None)
            if base is not None:
                return base if base.endswith("/") else base + "/"
    return None


def registry_name(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower()
    if host in REGISTRIES:
        return REGISTRIES[host]
    if host.endswith(APNIC_NIR_SUFFIX):
        return f"{host.removesuffix(APNIC_NIR_SUFFIX).upper()} (registro nacional, via APNIC)"
    return host


def parse_autnum(payload: object, asn: int, url: str) -> RegistryRecord:
    document = as_mapping(payload)
    if as_text(document.get("objectClassName")).lower() != "autnum":
        raise ProtocolError(f"Resposta RDAP de {registry_name(url)} não descreve um ASN")
    first = as_int(document.get("startAutnum"))
    last = as_int(document.get("endAutnum"))
    if first is not None and last is not None and not first <= asn <= last:
        raise ProtocolError(f"Resposta RDAP de {registry_name(url)} descreve outra faixa de ASN")
    return RegistryRecord(
        asn=asn,
        rdap_url=url,
        registry=registry_name(url),
        handle=as_text(document.get("handle")),
        name=as_text(document.get("name")),
        first_asn=first,
        last_asn=last,
        country=as_text(document.get("country"), 8).upper(),
        allocation=as_text(document.get("type")),
        statuses=tuple(text for text in (as_text(item) for item in as_list(document.get("status"))) if text),
        registered_at=event_date(document, "registration"),
        last_changed_at=event_date(document, "last changed"),
        organization=organization(document),
        description=description(document),
        abuse_emails=abuse_emails(document),
        whois_server=as_text(document.get("port43")),
    )


def organization(document: Mapping[str, object]) -> str:
    registrants = _entities_with_role(document, "registrant")
    for entity in registrants:
        if vcard_field(entity, "kind").lower() == "org":
            name = vcard_field(entity, "fn")
            if name:
                return name
    return ""


def description(document: Mapping[str, object]) -> str:
    for item in as_list(document.get("remarks")):
        remark = as_mapping(item)
        if as_text(remark.get("title")).lower() == "description":
            lines = (as_text(line) for line in as_list(remark.get("description"), MAX_DESCRIPTION_LINES))
            return as_text("; ".join(line for line in lines if line), MAX_DESCRIPTION_LENGTH)
    return ""


def abuse_emails(document: Mapping[str, object]) -> tuple[str, ...]:
    found: list[str] = []
    for entity in _entities_with_role(document, "abuse"):
        email = vcard_field(entity, "email").lower()
        if EMAIL.fullmatch(email) and email not in found:
            found.append(email)
    return tuple(found[:MAX_ABUSE_EMAILS])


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


def event_date(document: Mapping[str, object], action: str) -> datetime | None:
    for item in as_list(document.get("events")):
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


def _entities_with_role(document: Mapping[str, object], role: str) -> list[Mapping[str, object]]:
    found: list[Mapping[str, object]] = []
    pending: deque[tuple[Mapping[str, object], int]] = deque([(document, 0)])
    visited = 0
    while pending:
        current, depth = pending.popleft()
        for item in as_list(current.get("entities"), MAX_ENTITIES):
            visited += 1
            if visited > MAX_ENTITIES:
                return found
            entity = as_mapping(item)
            roles = {as_text(value).lower() for value in as_list(entity.get("roles"))}
            if role in roles:
                found.append(entity)
            if depth < MAX_ENTITY_DEPTH:
                pending.append((entity, depth + 1))
    return found


def _range(value: object) -> tuple[int, int] | None:
    match = RANGE.fullmatch(as_text(value))
    if match is None:
        return None
    first = int(match.group(1))
    last = int(match.group(2) or match.group(1))
    return (first, last) if first <= last else None

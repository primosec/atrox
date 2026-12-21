from __future__ import annotations

import ipaddress
import re
from collections.abc import Mapping
from urllib.parse import urlencode

from asn_explorer.domain.asn import MAX_ASN, format_asn
from asn_explorer.domain.errors import ProtocolError
from asn_explorer.domain.result import Section
from asn_explorer.domain.routing import (
    AnnouncedPrefix,
    IpOrigin,
    Neighbour,
    NeighbourPosition,
    NeighbourReport,
    PrefixReport,
    RoutingOverview,
)
from asn_explorer.infrastructure.json_payload import JsonFetcher, as_int, as_list, as_mapping, as_text

RIPESTAT_BASE = "https://stat.ripe.net/data/"
CALLS = {
    Section.ORIGIN: "network-info",
    Section.OVERVIEW: "as-overview",
    Section.PREFIXES: "announced-prefixes",
    Section.NEIGHBOURS: "asn-neighbours",
}
SMALL_RESPONSE_BYTES = 262_144
LARGE_RESPONSE_BYTES = 16_777_216
MAX_PREFIXES = 100_000
MAX_NEIGHBOURS = 20_000
MAX_ORIGIN_ASNS = 10
MAX_TIMELINES = 100
MAX_MESSAGE_LENGTH = 200
POSITIONS = {position.value: position for position in NeighbourPosition}
TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")


class RipestatRouting:
    def __init__(self, fetcher: JsonFetcher, *, source_app: str, base_url: str = RIPESTAT_BASE) -> None:
        self._fetcher = fetcher
        self._source_app = source_app
        self._base_url = base_url if base_url.endswith("/") else base_url + "/"

    def endpoint(self, section: Section) -> str:
        return f"{self._base_url}{CALLS[section]}/data.json"

    def url_for(self, section: Section, resource: str) -> str:
        query = urlencode({"resource": _resource(section, resource), "sourceapp": self._source_app})
        return f"{self.endpoint(section)}?{query}"

    def origin(self, address: str, *, timeout: float) -> IpOrigin:
        data = self._data(Section.ORIGIN, address, timeout, SMALL_RESPONSE_BYTES)
        return parse_origin(data, address)

    def overview(self, asn: int, *, timeout: float) -> RoutingOverview:
        return parse_overview(self._data(Section.OVERVIEW, str(asn), timeout, SMALL_RESPONSE_BYTES))

    def announced_prefixes(self, asn: int, *, timeout: float) -> PrefixReport:
        return parse_prefixes(self._data(Section.PREFIXES, str(asn), timeout, LARGE_RESPONSE_BYTES))

    def neighbours(self, asn: int, *, timeout: float) -> NeighbourReport:
        return parse_neighbours(self._data(Section.NEIGHBOURS, str(asn), timeout, LARGE_RESPONSE_BYTES))

    def _data(self, section: Section, resource: str, timeout: float, max_bytes: int) -> Mapping[str, object]:
        document = self._fetcher.fetch_json(self.url_for(section, resource), timeout=timeout, max_bytes=max_bytes)
        return unwrap(document.payload, CALLS[section])


def unwrap(payload: object, call: str) -> Mapping[str, object]:
    document = as_mapping(payload)
    status = as_text(document.get("status")).lower()
    if status != "ok":
        detail = _error_message(document) or f"situação {status or 'ausente'}"
        raise ProtocolError(f"RIPEstat {call} recusou a consulta: {detail}")
    data = document.get("data")
    if not isinstance(data, dict):
        raise ProtocolError(f"RIPEstat {call} respondeu sem dados")
    return as_mapping(data)


def parse_origin(data: Mapping[str, object], address: str) -> IpOrigin:
    asns: list[int] = []
    for item in as_list(data.get("asns"), MAX_ORIGIN_ASNS):
        number = as_int(item)
        if number is not None and 0 < number <= MAX_ASN and number not in asns:
            asns.append(number)
    prefix = as_text(data.get("prefix"), 64)
    return IpOrigin(address, prefix if _network(prefix) else "", tuple(asns))


def parse_overview(data: Mapping[str, object]) -> RoutingOverview:
    announced = data.get("announced")
    block = as_mapping(data.get("block"))
    return RoutingOverview(
        holder=as_text(data.get("holder")),
        announced=announced if isinstance(announced, bool) else None,
        block=as_text(block.get("desc")),
    )


def parse_prefixes(data: Mapping[str, object]) -> PrefixReport:
    raw = data.get("prefixes")
    if not isinstance(raw, list):
        raise ProtocolError("RIPEstat announced-prefixes sem lista de prefixos")
    window_end = as_text(data.get("query_endtime"), 32)
    entries = [as_mapping(item) for item in raw[:MAX_PREFIXES]]
    data_end = _latest_end(entries)
    reference = data_end or window_end
    seen: dict[str, AnnouncedPrefix] = {}
    discarded = 0
    for entry in entries:
        network = _network(as_text(entry.get("prefix"), 64))
        if network is None:
            discarded += 1
            continue
        active = _active(entry, reference)
        previous = seen.get(str(network))
        seen[str(network)] = AnnouncedPrefix(network, active or (previous is not None and previous.active))
    ordered = sorted(
        seen.values(), key=lambda item: (item.network.version, item.network.prefixlen, item.network.network_address)
    )
    return PrefixReport(
        prefixes=tuple(ordered),
        window_start=as_text(data.get("query_starttime"), 32),
        window_end=window_end,
        discarded=discarded,
        truncated=len(raw) > MAX_PREFIXES,
        data_end=data_end,
    )


def parse_neighbours(data: Mapping[str, object]) -> NeighbourReport:
    raw = data.get("neighbours")
    if not isinstance(raw, list):
        raise ProtocolError("RIPEstat asn-neighbours sem lista de vizinhos")
    neighbours: dict[tuple[int, NeighbourPosition], Neighbour] = {}
    discarded = 0
    for item in raw[:MAX_NEIGHBOURS]:
        neighbour = _neighbour(as_mapping(item))
        if neighbour is None:
            discarded += 1
            continue
        neighbours.setdefault((neighbour.asn, neighbour.position), neighbour)
    ordered = sorted(neighbours.values(), key=lambda item: (-item.power, item.asn, item.position.value))
    return NeighbourReport(tuple(ordered), as_text(data.get("query_endtime"), 32), discarded)


def _neighbour(entry: Mapping[str, object]) -> Neighbour | None:
    number = as_int(entry.get("asn"))
    position = POSITIONS.get(as_text(entry.get("type")).lower())
    if number is None or not 0 < number <= MAX_ASN or position is None:
        return None
    return Neighbour(
        asn=number,
        position=position,
        power=max(0, as_int(entry.get("power")) or 0),
        ipv4_peers=max(0, as_int(entry.get("v4_peers")) or 0),
        ipv6_peers=max(0, as_int(entry.get("v6_peers")) or 0),
    )


def _active(entry: Mapping[str, object], reference: str) -> bool:
    if not reference:
        return True
    return reference in _end_times(entry)


def _latest_end(entries: list[Mapping[str, object]]) -> str:
    ends = [end for entry in entries for end in _end_times(entry) if TIMESTAMP.fullmatch(end)]
    return max(ends, default="")


def _end_times(entry: Mapping[str, object]) -> tuple[str, ...]:
    timelines = [as_mapping(item) for item in as_list(entry.get("timelines"), MAX_TIMELINES)]
    return tuple(as_text(timeline.get("endtime"), 32) for timeline in timelines)


def _network(text: str) -> ipaddress.IPv4Network | ipaddress.IPv6Network | None:
    if "/" not in text:
        return None
    try:
        return ipaddress.ip_network(text, strict=True)
    except ValueError:
        return None


def _resource(section: Section, resource: str) -> str:
    if section is Section.ORIGIN or not resource.isdigit():
        return resource
    return format_asn(int(resource))


def _error_message(document: Mapping[str, object]) -> str:
    for item in as_list(document.get("messages")):
        parts = as_list(item)
        if len(parts) >= 2 and as_text(parts[0]).lower() == "error":
            return as_text(parts[1], MAX_MESSAGE_LENGTH)
    return ""

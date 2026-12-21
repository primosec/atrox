from __future__ import annotations

import ipaddress
from typing import Any

import pytest

from asn_explorer.domain.errors import ProtocolError
from asn_explorer.domain.result import Section
from asn_explorer.domain.routing import NeighbourPosition
from asn_explorer.infrastructure.ripestat import (
    LARGE_RESPONSE_BYTES,
    RipestatRouting,
    parse_neighbours,
    parse_origin,
    parse_overview,
    parse_prefixes,
    unwrap,
)
from tests.fakes import FakeJsonFetcher

END = "2026-12-18T00:00:00"


def envelope(data: object, status: str = "ok", messages: list[list[str]] | None = None) -> dict[str, Any]:
    return {"status": status, "messages": messages or [], "data": data}


def timeline(end: str = END) -> list[dict[str, str]]:
    return [{"starttime": "2026-12-04T00:00:00", "endtime": end}]


def test_urls_carry_asn_prefix_and_source_app() -> None:
    routing = RipestatRouting(FakeJsonFetcher(), source_app="atrox-test")

    assert routing.url_for(Section.PREFIXES, "13335") == (
        "https://stat.ripe.net/data/announced-prefixes/data.json?resource=AS13335&sourceapp=atrox-test"
    )
    assert routing.url_for(Section.ORIGIN, "2001:db8::1") == (
        "https://stat.ripe.net/data/network-info/data.json?resource=2001%3Adb8%3A%3A1&sourceapp=atrox-test"
    )


def test_source_calls_unwrap_payloads() -> None:
    routing = RipestatRouting(FakeJsonFetcher(), source_app="t")
    url = routing.url_for(Section.NEIGHBOURS, "13335")
    fetcher = FakeJsonFetcher(documents={url: envelope({"neighbours": []})})

    report = RipestatRouting(fetcher, source_app="t").neighbours(13335, timeout=3)

    assert report.neighbours == ()
    assert fetcher.calls == [(url, LARGE_RESPONSE_BYTES, "application/json")]


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        (envelope({}, "error", [["error", "Resource not found"]]), "Resource not found"),
        ({"status": "maintenance"}, "situação maintenance"),
        ({}, "situação ausente"),
        (envelope(["lista"]), "sem dados"),
    ],
)
def test_unwrap_rejects_bad_envelopes(payload: object, message: str) -> None:
    with pytest.raises(ProtocolError, match=message):
        unwrap(payload, "as-overview")


def test_origin_filters_invalid_and_duplicate_asns() -> None:
    origin = parse_origin(
        {"asns": ["13335", 13335, "abc", 0, True, 5_000_000_000, "64500"], "prefix": "1.1.1.0/24"}, "1.1.1.1"
    )

    assert origin.asns == (13335, 64500)
    assert origin.prefix == "1.1.1.0/24"


def test_origin_with_invalid_prefix_keeps_it_empty() -> None:
    assert parse_origin({"asns": [], "prefix": "<script>"}, "8.8.8.8").prefix == ""


def test_overview_fields() -> None:
    overview = parse_overview({"holder": "EXAMPLENET", "announced": True, "block": {"desc": "Assigned by ARIN"}})

    assert (overview.holder, overview.announced, overview.block) == ("EXAMPLENET", True, "Assigned by ARIN")
    assert parse_overview({"announced": "yes"}).announced is None


def test_prefixes_are_sorted_classified_and_deduplicated() -> None:
    report = parse_prefixes(
        {
            "query_starttime": "2026-12-04T00:00:00",
            "query_endtime": END,
            "prefixes": [
                {"prefix": "2001:db8::/32", "timelines": timeline()},
                {"prefix": "198.51.100.0/24", "timelines": timeline("2026-12-10T00:00:00")},
                {"prefix": "192.0.2.0/23", "timelines": timeline()},
                {"prefix": "192.0.2.0/23", "timelines": timeline("2026-12-05T00:00:00")},
                {"prefix": "192.0.2.1/24", "timelines": timeline()},
                {"prefix": "lixo"},
                "lixo",
            ],
        }
    )

    assert [item.text for item in report.prefixes] == ["192.0.2.0/23", "198.51.100.0/24", "2001:db8::/32"]
    assert [item.text for item in report.withdrawn] == ["198.51.100.0/24"]
    assert report.discarded == 3
    assert (len(report.ipv4), len(report.ipv6)) == (2, 1)
    assert report.window_end == END


def test_address_space_collapses_overlaps() -> None:
    report = parse_prefixes(
        {
            "query_endtime": END,
            "prefixes": [
                {"prefix": "10.0.0.0/8", "timelines": timeline()},
                {"prefix": "10.1.0.0/16", "timelines": timeline()},
                {"prefix": "2001:db8::/47", "timelines": timeline()},
                {"prefix": "2001:db8:2::/64", "timelines": timeline()},
            ],
        }
    )

    assert report.ipv4_addresses == 2**24
    assert report.ipv6_slash48 == 2


def test_lagging_source_does_not_mark_every_prefix_as_withdrawn() -> None:
    report = parse_prefixes(
        {
            "query_endtime": END,
            "prefixes": [
                {"prefix": "192.0.2.0/24", "timelines": timeline("2026-12-17T16:00:00")},
                {"prefix": "198.51.100.0/24", "timelines": timeline("2026-12-10T00:00:00")},
            ],
        }
    )

    assert report.lagging
    assert report.data_end == "2026-12-17T16:00:00"
    assert [item.text for item in report.withdrawn] == ["198.51.100.0/24"]


def test_up_to_date_source_is_not_lagging() -> None:
    report = parse_prefixes({"query_endtime": END, "prefixes": [{"prefix": "192.0.2.0/24", "timelines": timeline()}]})

    assert not report.lagging
    assert report.withdrawn == ()


def test_malformed_end_times_are_ignored_when_finding_the_data_end() -> None:
    report = parse_prefixes(
        {"query_endtime": END, "prefixes": [{"prefix": "192.0.2.0/24", "timelines": timeline("9999-zz")}]}
    )

    assert report.data_end == ""
    assert [item.text for item in report.withdrawn] == ["192.0.2.0/24"]


def test_prefix_without_window_end_counts_as_active() -> None:
    report = parse_prefixes({"prefixes": [{"prefix": "192.0.2.0/24"}]})

    assert report.prefixes[0].network == ipaddress.ip_network("192.0.2.0/24")
    assert report.withdrawn == ()


def test_missing_prefix_list_is_protocol_error() -> None:
    with pytest.raises(ProtocolError, match="sem lista de prefixos"):
        parse_prefixes({})


def test_neighbours_are_ordered_by_power() -> None:
    report = parse_neighbours(
        {
            "query_endtime": "2026-12-17T00:00:00",
            "neighbours": [
                {"asn": 3356, "type": "left", "power": 50, "v4_peers": 10, "v6_peers": 2},
                {"asn": 1299, "type": "left", "power": 900, "v4_peers": 300, "v6_peers": 200},
                {"asn": 64500 + 100_000, "type": "right", "power": 3},
                {"asn": 1299, "type": "left", "power": 1},
                {"asn": 7018, "type": "uncertain", "power": -5},
                {"asn": "x", "type": "left"},
                {"asn": 1, "type": "sideways"},
            ],
        }
    )

    assert [item.asn for item in report.neighbours] == [1299, 3356, 164500, 7018]
    assert report.neighbours[-1].power == 0
    assert report.count(NeighbourPosition.LEFT) == 2
    assert report.count(NeighbourPosition.RIGHT) == 1
    assert report.count(NeighbourPosition.UNCERTAIN) == 1
    assert report.discarded == 2


def test_missing_neighbour_list_is_protocol_error() -> None:
    with pytest.raises(ProtocolError, match="sem lista de vizinhos"):
        parse_neighbours({"neighbours": "x"})

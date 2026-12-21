from __future__ import annotations

from dataclasses import replace

import pytest

from asn_explorer.application.options import ExplorerOptions
from asn_explorer.domain.errors import InvalidOptionError, NetworkError, ResourceNotFoundError
from asn_explorer.domain.result import Section
from asn_explorer.domain.routing import IpOrigin
from tests.fakes import DIRECTORY_URL, FakeRegistry, FakeRouting, build_service, make_prefixes


def test_plan_for_asn_lists_every_query_without_network() -> None:
    registry, routing = FakeRegistry(), FakeRouting()

    plan = build_service(registry, routing).plan("AS13335")

    assert [query.section for query in plan] == [
        Section.REGISTRY,
        Section.REGISTRY,
        Section.OVERVIEW,
        Section.PREFIXES,
        Section.NEIGHBOURS,
    ]
    assert plan[0].destination == DIRECTORY_URL
    assert "autnum/13335" in plan[1].destination
    assert plan[2].destination.endswith("?resource=13335")
    assert all("o alvo não é contatado" in query.traffic for query in plan)
    assert registry.calls == []
    assert routing.calls == []


def test_plan_for_ip_starts_with_origin_and_uses_placeholders() -> None:
    plan = build_service().plan("1.1.1.1")

    assert plan[0].section is Section.ORIGIN
    assert plan[0].destination.endswith("?resource=1.1.1.1")
    assert "autnum/<ASN de origem>" in plan[2].destination
    assert plan[3].destination.endswith("para o ASN de origem")


def test_registry_only_plan_has_no_routing_queries() -> None:
    plan = build_service().plan("AS13335", ExplorerOptions(include_routing=False))

    assert {query.section for query in plan} == {Section.REGISTRY}


def test_registry_only_with_ip_is_refused() -> None:
    with pytest.raises(InvalidOptionError, match="registry-only"):
        build_service().plan("1.1.1.1", ExplorerOptions(include_routing=False))


def test_full_exploration_of_asn() -> None:
    registry, routing = FakeRegistry(), FakeRouting()

    result = build_service(registry, routing).explore("AS13335")

    assert result.succeeded
    assert not result.partial
    assert result.asn == 13335
    assert result.registry is not None
    assert result.registry.organization == "Example Networks, Inc."
    assert result.overview is not None
    assert result.prefixes is not None
    assert result.neighbours is not None
    assert registry.calls == [13335]
    assert [section for section, _ in routing.calls] == [Section.OVERVIEW, Section.PREFIXES, Section.NEIGHBOURS]
    assert result.duration_seconds == pytest.approx(0.5)
    assert [source.url for source in result.sources][:2] == [
        DIRECTORY_URL,
        "https://rdap.arin.net/registry/autnum/13335",
    ]


def test_one_failed_section_keeps_the_others() -> None:
    routing = FakeRouting(errors={Section.PREFIXES: NetworkError("stat.ripe.net respondeu HTTP 503")})

    result = build_service(routing=routing).explore("AS13335")

    assert result.succeeded
    assert result.partial
    assert result.prefixes is None
    assert result.neighbours is not None
    assert [error.describe for error in result.errors] == ["Prefixos anunciados: stat.ripe.net respondeu HTTP 503"]


def test_every_section_failing_is_not_a_success() -> None:
    failure = NetworkError("sem rede")
    registry = FakeRegistry(error=ResourceNotFoundError("não encontrado"))
    routing = FakeRouting(errors=dict.fromkeys(Section, failure))

    result = build_service(registry, routing).explore("AS13335")

    assert not result.succeeded
    assert len(result.errors) == 4
    assert result.sources[0].url == DIRECTORY_URL
    assert all("autnum" not in source.url for source in result.sources)


def test_registry_only_skips_routing() -> None:
    routing = FakeRouting()

    result = build_service(routing=routing).explore("AS13335", ExplorerOptions(include_routing=False))

    assert result.succeeded
    assert routing.calls == []
    assert result.skipped == (Section.OVERVIEW, Section.PREFIXES, Section.NEIGHBOURS)


def test_ip_target_explores_its_origin_asn() -> None:
    registry, routing = FakeRegistry(), FakeRouting()

    result = build_service(registry, routing).explore("1.1.1.1")

    assert result.origin == IpOrigin("1.1.1.1", "1.1.1.0/24", (13335,))
    assert result.asn == 13335
    assert registry.calls == [13335]
    assert routing.calls[0] == (Section.ORIGIN, "1.1.1.1")
    assert result.sources[0].url.endswith("?resource=1.1.1.1")


def test_unannounced_ip_stops_with_note() -> None:
    registry = FakeRegistry()
    routing = FakeRouting(origin_result=IpOrigin("8.8.8.8", "", ()))

    result = build_service(registry, routing).explore("8.8.8.8")

    assert not result.succeeded
    assert result.asn is None
    assert registry.calls == []
    assert result.notes == ("8.8.8.8 não aparece anunciado no BGP: nenhum ASN de origem para explorar",)


def test_multiple_origin_asns_are_reported() -> None:
    routing = FakeRouting(origin_result=IpOrigin("1.1.1.1", "1.1.1.0/24", (13335, 64_500 + 100_000)))

    result = build_service(routing=routing).explore("1.1.1.1")

    assert result.asn == 13335
    assert "MOAS" in result.notes[0]
    assert "AS164500" in result.notes[0]


def test_origin_failure_stops_exploration() -> None:
    registry = FakeRegistry()
    routing = FakeRouting(errors={Section.ORIGIN: NetworkError("tempo esgotado")})

    result = build_service(registry, routing).explore("1.1.1.1")

    assert not result.succeeded
    assert registry.calls == []
    assert result.errors[0].describe == "Origem do IP: tempo esgotado"


def test_lagging_routing_data_is_explained_in_the_notes() -> None:
    lagging = replace(make_prefixes("192.0.2.0/24"), data_end="2026-12-17T16:00:00")
    routing = FakeRouting(prefixes_result=lagging)

    result = build_service(routing=routing).explore("AS13335")

    assert any("vão só até 2026-12-17T16:00:00" in note for note in result.notes)


def test_up_to_date_routing_data_adds_no_lag_note() -> None:
    result = build_service().explore("AS13335")

    assert not any("vão só até" in note for note in result.notes)

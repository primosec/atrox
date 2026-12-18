from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from asn_explorer.domain.errors import ProtocolError, ResourceNotFoundError
from asn_explorer.infrastructure.rdap import (
    IANA_ASN_DIRECTORY,
    RDAP_ACCEPT,
    IanaRdapRegistry,
    parse_autnum,
    parse_directory,
    rdap_base_for,
    registry_name,
)
from tests.fakes import FakeJsonFetcher

DIRECTORY: dict[str, Any] = {
    "services": [
        [["1-1876", "13312-15359"], ["https://rdap.arin.net/registry/", "http://rdap.arin.net/registry/"]],
        [["3154-3353", "2043"], ["http://plain.example/", "https://rdap.db.ripe.net"]],
        [["27648-28671"], ["http://only-plain.example/"]],
        [["bad", "10-5"], ["https://ignored.example/"]],
        "lixo",
        [["999"]],
    ]
}
URL = "https://rdap.arin.net/registry/autnum/64999"


def vcard(*fields: tuple[str, object]) -> list[object]:
    return ["vcard", [["version", {}, "text", "4.0"], *([name, {}, "text", value] for name, value in fields)]]


def entity(handle: str, roles: list[str], *fields: tuple[str, object], **extra: object) -> dict[str, object]:
    return {"handle": handle, "roles": roles, "vcardArray": vcard(*fields), **extra}


def autnum(**changes: object) -> dict[str, object]:
    document: dict[str, object] = {
        "objectClassName": "autnum",
        "handle": "AS64999",
        "startAutnum": 64999,
        "endAutnum": 64999,
        "name": "EXAMPLE-AS",
        "country": "br",
        "type": "DIRECT ALLOCATION",
        "status": ["active"],
        "port43": "whois.example.net",
        "events": [
            {"eventAction": "registration", "eventDate": "2010-07-14T18:35:57-04:00"},
            {"eventAction": "last changed", "eventDate": "2017-02-17T18:04:32Z"},
        ],
        "remarks": [{"title": "description", "description": ["Example Networks", "Sao Paulo"]}],
        "entities": [
            entity("ORG-1", ["registrant"], ("kind", "org"), ("fn", "Example Networks Ltda")),
            entity("MAINT-1", ["registrant"], ("kind", "individual"), ("fn", "Pessoa Exemplo")),
            entity(
                "ABUSE-1",
                ["abuse"],
                ("kind", "group"),
                ("fn", "Abuse"),
                ("email", "Abuse@Example.NET"),
                entities=[entity("ABUSE-2", ["abuse"], ("email", "abuse@example.net"))],
            ),
            entity("TECH-1", ["technical"], ("kind", "individual"), ("fn", "Pessoa Tecnica"), ("email", "p@x.net")),
        ],
    }
    document.update(changes)
    return document


def test_directory_parses_ranges_and_skips_garbage() -> None:
    services = parse_directory(DIRECTORY)

    assert len(services) == 3
    assert services[0][0] == ((1, 1876), (13312, 15359))
    assert services[1][0] == ((3154, 3353), (2043, 2043))


def test_directory_prefers_https_endpoint() -> None:
    services = parse_directory(DIRECTORY)

    assert rdap_base_for(services, 13335) == "https://rdap.arin.net/registry/"
    assert rdap_base_for(services, 2043) == "https://rdap.db.ripe.net/"
    assert rdap_base_for(services, 28000) is None
    assert rdap_base_for(services, 400_000) is None


@pytest.mark.parametrize("payload", [{}, {"services": "x"}, {"services": [[["bad"], ["https://x/"]]]}, []])
def test_invalid_directory_is_a_protocol_error(payload: object) -> None:
    with pytest.raises(ProtocolError, match="Diretório RDAP"):
        parse_directory(payload)


def test_registry_fetches_directory_once_and_follows_it() -> None:
    fetcher = FakeJsonFetcher(
        documents={
            IANA_ASN_DIRECTORY: DIRECTORY,
            "https://rdap.arin.net/registry/autnum/13335": autnum(startAutnum=13335, endAutnum=13335),
            "https://rdap.arin.net/registry/autnum/100": autnum(startAutnum=100, endAutnum=100),
        },
        final_urls={"https://rdap.arin.net/registry/autnum/100": "https://rdap.lacnic.net/rdap/autnum/100"},
    )
    registry = IanaRdapRegistry(fetcher)

    first = registry.autnum(13335, timeout=5)
    second = registry.autnum(100, timeout=5)

    assert [call[0] for call in fetcher.calls] == [
        IANA_ASN_DIRECTORY,
        "https://rdap.arin.net/registry/autnum/13335",
        "https://rdap.arin.net/registry/autnum/100",
    ]
    assert fetcher.calls[1][2] == RDAP_ACCEPT
    assert first.registry == "ARIN"
    assert second.rdap_url == "https://rdap.lacnic.net/rdap/autnum/100"
    assert second.registry == "LACNIC"


def test_asn_outside_directory_is_not_found() -> None:
    registry = IanaRdapRegistry(FakeJsonFetcher(documents={IANA_ASN_DIRECTORY: DIRECTORY}))

    with pytest.raises(ResourceNotFoundError, match="AS400000"):
        registry.autnum(400_000, timeout=5)


def test_autnum_fields_are_extracted() -> None:
    record = parse_autnum(autnum(), 64999, URL)

    assert record.handle == "AS64999"
    assert record.name == "EXAMPLE-AS"
    assert record.country == "BR"
    assert record.allocation == "DIRECT ALLOCATION"
    assert record.statuses == ("active",)
    assert record.registered_at == datetime(2010, 7, 14, 22, 35, 57, tzinfo=UTC)
    assert record.last_changed_at == datetime(2017, 2, 17, 18, 4, 32, tzinfo=UTC)
    assert record.organization == "Example Networks Ltda"
    assert record.description == "Example Networks; Sao Paulo"
    assert record.abuse_emails == ("abuse@example.net",)
    assert record.whois_server == "whois.example.net"
    assert not record.covers_range


def test_names_of_individuals_are_never_extracted() -> None:
    record = parse_autnum(autnum(), 64999, URL)

    text = repr(record)
    assert "Pessoa" not in text
    assert "p@x.net" not in text


def test_organization_requires_registrant_of_kind_org() -> None:
    document = autnum(entities=[entity("MAINT-1", ["registrant"], ("kind", "individual"), ("fn", "Pessoa"))])

    assert parse_autnum(document, 64999, URL).organization == ""


def test_invalid_abuse_emails_are_dropped() -> None:
    document = autnum(
        entities=[
            entity("A", ["abuse"], ("email", "não é email")),
            entity("B", ["abuse"], ("email", "abuse@example")),
            entity("C", ["abuse"], ("email", ["lista"])),
        ]
    )

    assert parse_autnum(document, 64999, URL).abuse_emails == ()


def test_range_record_is_reported() -> None:
    record = parse_autnum(autnum(startAutnum=64990, endAutnum=65000), 64999, URL)

    assert record.covers_range
    assert (record.first_asn, record.last_asn) == (64990, 65000)


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"objectClassName": "domain"}, "não descreve um ASN"),
        ({"startAutnum": 1, "endAutnum": 2}, "outra faixa"),
    ],
)
def test_wrong_documents_are_protocol_errors(changes: dict[str, object], message: str) -> None:
    with pytest.raises(ProtocolError, match=message):
        parse_autnum(autnum(**changes), 64999, URL)


def test_hostile_text_is_sanitized_and_limited() -> None:
    record = parse_autnum(autnum(name="EVIL\x1b[2J" + "A" * 400, events=[{"eventAction": "registration"}]), 64999, URL)

    assert "\x1b" not in record.name
    assert len(record.name) <= 256
    assert record.registered_at is None


def test_deeply_nested_entities_are_bounded() -> None:
    nested: dict[str, object] = entity("LEAF", ["abuse"], ("email", "deep@example.net"))
    for level in range(10):
        nested = entity(f"L{level}", ["technical"], entities=[nested])
    wide = [entity(f"W{index}", ["abuse"], ("email", f"a{index}@example.net")) for index in range(500)]

    assert parse_autnum(autnum(entities=[nested]), 64999, URL).abuse_emails == ()
    assert len(parse_autnum(autnum(entities=wide), 64999, URL).abuse_emails) == 5


@pytest.mark.parametrize(
    ("url", "name"),
    [
        ("https://rdap.db.ripe.net/autnum/3333", "RIPE NCC"),
        ("https://rdap.registro.br/autnum/28573", "NIC.br (registro nacional, via LACNIC)"),
        ("https://jpnic.rdap.apnic.net/autnum/2497", "JPNIC (registro nacional, via APNIC)"),
        ("https://rdap.unknown.example/autnum/1", "rdap.unknown.example"),
    ],
)
def test_registry_names(url: str, name: str) -> None:
    assert registry_name(url) == name

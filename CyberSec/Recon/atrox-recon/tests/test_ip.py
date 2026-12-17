from __future__ import annotations

import ipaddress

from atrox_recon.config.settings import ReconConfig
from atrox_recon.domain.dns import RecordType
from atrox_recon.domain.errors import NetworkError
from atrox_recon.domain.intel import AsnInfo, IpInfo
from atrox_recon.domain.modules import ModuleStatus
from atrox_recon.modules.ip_intel import (
    analyze_addresses,
    cymru_origin_name,
    parse_as_name,
    parse_ip_network,
    parse_origin,
)
from tests.fakes import FakeDirectory, FakeJsonFetcher, make_context, populated_resolver

IP_URL = "https://rdap.ripe.test/ip/93.184.216.34"
IP_PAYLOAD: dict[str, object] = {
    "handle": "93.184.216.0 - 93.184.216.255",
    "startAddress": "93.184.216.0",
    "endAddress": "93.184.216.255",
    "name": "EDGECAST-NETBLK-03",
    "country": "EU",
    "cidr0_cidrs": [{"v4prefix": "93.184.216.0", "length": 24}, {"v4prefix": "x", "length": True}],
    "entities": [{"roles": ["registrant"], "vcardArray": ["vcard", [["fn", {}, "text", "Edgecast Inc."]]]}],
}


def test_cymru_names() -> None:
    assert cymru_origin_name(ipaddress.ip_address("93.184.216.34")) == "34.216.184.93.origin.asn.cymru.com"
    name = cymru_origin_name(ipaddress.ip_address("2001:db8::1"))
    assert name.startswith("1.0.0.0.") and name.endswith(".8.b.d.0.1.0.0.2.origin6.asn.cymru.com")


def test_parse_cymru_answers() -> None:
    assert parse_origin("15133 13335 | 93.184.216.0/24 | EU | ripencc | 2008-06-02") == AsnInfo(
        number=15133, prefix="93.184.216.0/24", country="EU", registry="ripencc"
    )
    assert parse_origin("lixo") is None
    assert parse_origin("x | y | z") is None
    assert parse_as_name("15133 | US | arin | 2000-03-30 | EDGECAST, US") == "EDGECAST, US"
    assert parse_as_name("15133 | US") == ""


def test_parse_ip_network() -> None:
    base = IpInfo(address="93.184.216.34", version=4, scope="público", is_global=True)

    info = parse_ip_network(IP_PAYLOAD, base, IP_URL)

    assert info.network_name == "EDGECAST-NETBLK-03"
    assert info.network_range == "93.184.216.0 - 93.184.216.255"
    assert info.cidrs == ("93.184.216.0/24",)
    assert info.organization == "Edgecast Inc."
    assert info.rdap_url == IP_URL


def test_analyze_public_address_with_rdap_and_asn() -> None:
    directory = FakeDirectory(addresses={"93.184.216.34": IP_URL})

    with make_context(populated_resolver()) as context:
        outcome = analyze_addresses(context, directory, FakeJsonFetcher({IP_URL: IP_PAYLOAD}), ["93.184.216.34"])

    assert outcome.status is ModuleStatus.OK
    assert outcome.data is not None
    info = outcome.data.addresses[0]
    assert info.asn == AsnInfo(15133, "93.184.216.0/24", "EU", "ripencc", "EDGECAST, US")
    assert info.organization == "Edgecast Inc."


def test_private_address_is_not_queried() -> None:
    resolver = populated_resolver()
    fetcher = FakeJsonFetcher()

    with make_context(resolver) as context:
        outcome = analyze_addresses(context, FakeDirectory(), fetcher, ["10.0.0.1", "10.0.0.1"])

    assert outcome.data is not None
    assert len(outcome.data.addresses) == 1
    assert outcome.data.addresses[0].notes
    assert resolver.calls == []
    assert fetcher.calls == []


def test_rdap_failure_keeps_asn_and_marks_failure() -> None:
    directory = FakeDirectory(addresses={"93.184.216.34": IP_URL})
    fetcher = FakeJsonFetcher({IP_URL: NetworkError("indisponível")})

    with make_context(populated_resolver()) as context:
        outcome = analyze_addresses(context, directory, fetcher, ["93.184.216.34"])

    assert outcome.status is ModuleStatus.FAILED
    assert outcome.data is not None
    assert outcome.data.addresses[0].asn is not None
    assert "indisponível" in outcome.errors[0]


def test_address_limit_is_respected() -> None:
    addresses = [f"10.0.0.{index}" for index in range(1, 6)]

    with make_context(config=ReconConfig(max_ip_lookups=2)) as context:
        outcome = analyze_addresses(context, FakeDirectory(), FakeJsonFetcher(), addresses)

    assert outcome.data is not None
    assert len(outcome.data.addresses) == 2
    assert outcome.data.not_queried == ("10.0.0.3", "10.0.0.4", "10.0.0.5")
    assert outcome.note


def test_asn_lookup_failure_is_reported() -> None:
    resolver = populated_resolver()
    resolver.set("34.216.184.93.origin.asn.cymru.com", RecordType.TXT, NetworkError("sem rota"))
    directory = FakeDirectory(addresses={"93.184.216.34": IP_URL})

    with make_context(resolver) as context:
        outcome = analyze_addresses(context, directory, FakeJsonFetcher({IP_URL: IP_PAYLOAD}), ["93.184.216.34"])

    assert outcome.data is not None
    assert outcome.data.addresses[0].asn is None
    assert any("ASN" in error for error in outcome.errors)

from __future__ import annotations

import json
import ssl
from datetime import UTC, datetime, timedelta

import pytest

from atrox_recon.domain.errors import (
    NetworkError,
    ProtocolError,
    QueryTimeoutError,
    ResourceNotFoundError,
    ResponseTooLargeError,
)
from atrox_recon.domain.findings import Severity
from atrox_recon.domain.intel import RdapDomainInfo
from atrox_recon.domain.modules import ModuleStatus
from atrox_recon.infrastructure.json_fetcher import HttpsJsonFetcher
from atrox_recon.infrastructure.rdap_directory import IanaRdapDirectory, parse_services
from atrox_recon.modules.rdap_intel import lookup_registration, parse_domain_registration, registration_findings
from tests.fakes import NOW, FakeDirectory, FakeJsonFetcher, make_context
from tests.http_fakes import ConnectionScript, FakeResponse

RDAP_URL = "https://rdap.test/domain/example.com"
DOMAIN_PAYLOAD: dict[str, object] = {
    "objectClassName": "domain",
    "handle": "2336799_DOMAIN_COM-VRSN",
    "ldhName": "EXAMPLE.COM",
    "status": ["client delete prohibited", "client transfer prohibited"],
    "events": [
        {"eventAction": "registration", "eventDate": "1995-08-14T04:00:00Z"},
        {"eventAction": "expiration", "eventDate": "2027-08-13T04:00:00Z"},
        {"eventAction": "last changed", "eventDate": "2026-08-14T07:01:44Z"},
    ],
    "nameservers": [{"ldhName": "A.IANA-SERVERS.NET"}, {"ldhName": "B.IANA-SERVERS.NET"}],
    "secureDNS": {"delegationSigned": True},
    "entities": [
        {
            "roles": ["registrar"],
            "publicIds": [{"type": "IANA Registrar ID", "identifier": "376"}],
            "vcardArray": ["vcard", [["version", {}, "text", "4.0"], ["fn", {}, "text", "RESERVED-Internet Assigned"]]],
            "entities": [
                {"roles": ["registrant"], "vcardArray": ["vcard", [["org", {}, "text", "REDACTED FOR PRIVACY"]]]}
            ],
        }
    ],
}


def test_parse_domain_registration_extracts_public_fields() -> None:
    info = parse_domain_registration(DOMAIN_PAYLOAD, "example.com", RDAP_URL)

    assert info.registrar == "RESERVED-Internet Assigned"
    assert info.registrar_iana_id == "376"
    assert info.registered_at == datetime(1995, 8, 14, 4, tzinfo=UTC)
    assert info.expires_at == datetime(2027, 8, 13, 4, tzinfo=UTC)
    assert info.name_servers == ("a.iana-servers.net", "b.iana-servers.net")
    assert info.ldh_name == "example.com"
    assert info.delegation_signed is True
    assert not info.registrant_disclosed
    assert info.registrant_organization == ""


@pytest.mark.parametrize("payload", [None, [], "texto", {"events": "x", "entities": [1, "a"], "nameservers": {}}])
def test_parse_domain_registration_tolerates_unexpected_shapes(payload: object) -> None:
    info = parse_domain_registration(payload, "example.com", RDAP_URL)

    assert info.registrar == ""
    assert info.expires_at is None


def test_registration_findings() -> None:
    info = RdapDomainInfo(
        query_name="example.com",
        source_url=RDAP_URL,
        registered_at=NOW - timedelta(days=3),
        expires_at=NOW + timedelta(days=10),
        statuses=("client hold", "pending delete"),
        delegation_signed=False,
    )

    codes = {finding.code for finding in registration_findings(info, NOW, expiring_days=30, recent_days=30)}

    assert codes == {"rdap.expiring", "rdap.recent", "rdap.hold", "rdap.deletion", "rdap.no_dnssec"}


def test_expired_registration_is_high_severity() -> None:
    info = RdapDomainInfo(query_name="example.com", source_url=RDAP_URL, expires_at=NOW - timedelta(days=1))

    findings = registration_findings(info, NOW, expiring_days=30, recent_days=30)

    assert [(finding.code, finding.severity) for finding in findings] == [("rdap.expired", Severity.HIGH)]


def test_lookup_registration_uses_directory_and_fetcher() -> None:
    fetcher = FakeJsonFetcher({RDAP_URL: DOMAIN_PAYLOAD})

    with make_context() as context:
        outcome = lookup_registration(context, FakeDirectory({"example.com": RDAP_URL}), fetcher, "example.com")

    assert outcome.status is ModuleStatus.OK
    assert outcome.data is not None
    assert outcome.data.registrar_iana_id == "376"
    assert [source.location for source in outcome.sources] == ["https://rdap.test/bootstrap/", RDAP_URL]


def test_lookup_registration_without_rdap_service_is_skipped() -> None:
    with make_context() as context:
        outcome = lookup_registration(context, FakeDirectory(), FakeJsonFetcher(), "example.de")

    assert outcome.status is ModuleStatus.SKIPPED
    assert ".de" in outcome.note


def test_lookup_registration_not_found_is_informative() -> None:
    fetcher = FakeJsonFetcher({RDAP_URL: ResourceNotFoundError("404")})

    with make_context() as context:
        outcome = lookup_registration(context, FakeDirectory({"example.com": RDAP_URL}), fetcher, "example.com")

    assert outcome.status is ModuleStatus.OK
    assert outcome.data is None
    assert outcome.findings[0].code == "rdap.not_found"


BOOTSTRAP_DNS = {
    "services": [
        [["com", "net"], ["http://rdap.verisign.test/com/v1/", "https://rdap.verisign.test/com/v1/"]],
        [["br"], ["https://rdap.registro.test/"]],
        [["somente-http"], ["http://inseguro.test/"]],
    ]
}
BOOTSTRAP_IPV4 = {
    "services": [
        [["93.0.0.0/8"], ["https://rdap.ripe.test/"]],
        [["93.184.0.0/16"], ["https://rdap.especifico.test"]],
    ]
}


def test_directory_resolves_domain_and_ip_endpoints() -> None:
    fetcher = FakeJsonFetcher(
        {"https://iana.test/dns.json": BOOTSTRAP_DNS, "https://iana.test/ipv4.json": BOOTSTRAP_IPV4}
    )
    directory = IanaRdapDirectory(fetcher, base_url="https://iana.test")

    assert (
        directory.domain_url("www.example.com", timeout=1) == "https://rdap.verisign.test/com/v1/domain/www.example.com"
    )
    assert directory.domain_url("example.com.br", timeout=1) == "https://rdap.registro.test/domain/example.com.br"
    assert directory.domain_url("example.somente-http", timeout=1) is None
    assert directory.domain_url("example.zz", timeout=1) is None
    assert directory.ip_url("93.184.216.34", timeout=1) == "https://rdap.especifico.test/ip/93.184.216.34"
    assert directory.ip_url("8.8.8.8", timeout=1) is None
    assert fetcher.calls.count("https://iana.test/dns.json") == 1


def test_parse_services_rejects_unexpected_document() -> None:
    with pytest.raises(ProtocolError):
        parse_services({"services": "nada"})


def fetcher_for(
    *responses: FakeResponse | Exception, host: str = "rdap.test"
) -> tuple[HttpsJsonFetcher, ConnectionScript]:
    script = ConnectionScript({("https", host, 443): list(responses)})
    return HttpsJsonFetcher(user_agent="teste", connection_factory=script), script


def test_fetch_json_parses_body_and_sends_headers() -> None:
    fetcher, script = fetcher_for(FakeResponse(body=json.dumps({"ok": True}).encode()))

    assert fetcher.fetch_json("https://rdap.test/x?y=1", timeout=5, max_bytes=1_000) == {"ok": True}
    method, path, headers = script.connections[0].requests[0]
    assert (method, path) == ("GET", "/x?y=1")
    assert headers["User-Agent"] == "teste"
    assert script.connections[0].closed


def test_fetch_json_follows_https_redirect() -> None:
    fetcher, script = fetcher_for(
        FakeResponse(status=302, headers=[("Location", "/final")]),
        FakeResponse(body=b"[1, 2]"),
    )

    assert fetcher.fetch_json("https://rdap.test/inicio", timeout=5, max_bytes=1_000) == [1, 2]
    assert [connection.requests[0][1] for connection in script.connections] == ["/inicio", "/final"]


@pytest.mark.parametrize("location", ["http://rdap.test/", "https://[", "//["])
def test_fetch_json_refuses_unsafe_or_malformed_redirect(location: str) -> None:
    fetcher, _ = fetcher_for(FakeResponse(status=301, headers=[("Location", location)]))

    with pytest.raises(ProtocolError):
        fetcher.fetch_json("https://rdap.test/", timeout=5, max_bytes=1_000)


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (FakeResponse(status=404), ResourceNotFoundError),
        (FakeResponse(status=429), NetworkError),
        (FakeResponse(status=500), NetworkError),
        (FakeResponse(body=b"{quebrado"), ProtocolError),
        (FakeResponse(body=b"x" * 2_000), ResponseTooLargeError),
        (TimeoutError(), QueryTimeoutError),
        (ConnectionResetError(104, "reset"), NetworkError),
        (ssl.SSLCertVerificationError("certificado"), NetworkError),
    ],
)
def test_fetch_json_errors(response: FakeResponse | Exception, error: type[Exception]) -> None:
    fetcher, _ = fetcher_for(response)

    with pytest.raises(error):
        fetcher.fetch_json("https://rdap.test/", timeout=5, max_bytes=1_000)


def test_fetch_json_rejects_non_https_url() -> None:
    fetcher, _ = fetcher_for()

    with pytest.raises(ProtocolError):
        fetcher.fetch_json("http://rdap.test/", timeout=5, max_bytes=1_000)

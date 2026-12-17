from __future__ import annotations

import threading

import pytest

from atrox_recon import TOOL_ID, TOOL_VERSION, api
from atrox_recon.application.cancellation import CancellationToken
from atrox_recon.application.options import ReconOptions
from atrox_recon.config.settings import ReconConfig
from atrox_recon.domain.dns import RecordType
from atrox_recon.domain.errors import ConfigurationError, InvalidTargetError, NetworkError, OperationCancelledError
from atrox_recon.domain.intel import TlsHandshake
from atrox_recon.domain.modules import ModuleName, ModuleStatus, TrafficClass
from tests.fakes import (
    FakeDirectory,
    FakeHttpProbe,
    FakeJsonFetcher,
    FakePassiveSource,
    FakeResolver,
    FakeTlsProbe,
    build_service,
    certificate,
    http_response,
    populated_resolver,
)
from tests.test_ip import IP_PAYLOAD, IP_URL
from tests.test_rdap import DOMAIN_PAYLOAD, RDAP_URL


def full_service(
    *,
    resolver: FakeResolver | None = None,
    directory: FakeDirectory | None = None,
    fetcher: FakeJsonFetcher | None = None,
    tls_probe: FakeTlsProbe | None = None,
    config: ReconConfig | None = None,
) -> api.ReconService:
    http_probe = FakeHttpProbe(
        {
            "https://example.com/": http_response("https://example.com/"),
            "http://example.com/": http_response("http://example.com/", 301, (("location", "https://example.com/"),)),
        }
    )
    return build_service(
        resolver=resolver or populated_resolver(),
        directory=directory or FakeDirectory({"example.com": RDAP_URL}, {"93.184.216.34": IP_URL}),
        fetcher=fetcher or FakeJsonFetcher({RDAP_URL: DOMAIN_PAYLOAD, IP_URL: IP_PAYLOAD}),
        tls_probe=tls_probe
        or FakeTlsProbe(TlsHandshake(verified=True, tls_version="TLSv1.3", certificate=certificate())),
        http_probe=http_probe,
        passive_sources=[FakePassiveSource(["www.example.com"])],
        config=config,
    )


def test_analyze_domain_returns_structured_result() -> None:
    result = full_service().analyze_domain("Example.com")

    assert result.status is ModuleStatus.OK
    assert result.tool_id == TOOL_ID
    assert result.tool_version == TOOL_VERSION
    assert result.domain is not None
    assert result.domain.ipv4_addresses == ("93.184.216.34",)
    assert result.rdap is not None
    assert result.rdap.registrar_iana_id == "376"
    assert result.ip is not None
    assert {info.address for info in result.ip.addresses} == {"93.184.216.34", "2606:2800:220:1:248:1893:25c8:1946"}
    assert result.tls is None
    assert result.http is None
    statuses = {module.module: module.status for module in result.modules}
    assert statuses[ModuleName.TLS] is ModuleStatus.SKIPPED
    assert statuses[ModuleName.HTTP] is ModuleStatus.SKIPPED
    assert statuses[ModuleName.SUBDOMAINS] is ModuleStatus.SKIPPED
    assert [module.module for module in result.modules] == list(ModuleName)


def test_active_modules_run_only_when_requested() -> None:
    tls_probe = FakeTlsProbe(TlsHandshake(verified=True, tls_version="TLSv1.3", certificate=certificate()))
    service = full_service(tls_probe=tls_probe)

    service.analyze_domain("example.com")
    assert tls_probe.calls == []

    result = service.analyze_domain(
        "example.com",
        ReconOptions(tls=True, http=True, subdomains=("api.example.com",), passive_sources=True),
    )

    assert tls_probe.calls == [("example.com", 443, True)]
    assert result.tls is not None
    assert result.http is not None
    assert result.subdomains is not None
    assert {entry.name for entry in result.subdomains.entries} == {"api.example.com", "www.example.com"}


def test_failure_in_one_module_keeps_others() -> None:
    directory = FakeDirectory({"example.com": RDAP_URL}, {"93.184.216.34": IP_URL})
    directory.error = NetworkError("RDAP indisponível")

    result = full_service(directory=directory).analyze_domain("example.com")

    rdap = result.module(ModuleName.RDAP)
    assert rdap is not None
    assert rdap.status is ModuleStatus.FAILED
    assert "RDAP indisponível" in rdap.errors[0]
    assert result.dns is not None
    assert result.status is ModuleStatus.PARTIAL


def test_unexpected_exception_is_contained() -> None:
    class ExplodingFetcher(FakeJsonFetcher):
        def fetch_json(self, url: str, *, timeout: float, max_bytes: int) -> object:
            raise ZeroDivisionError

    result = full_service(fetcher=ExplodingFetcher()).analyze_domain("example.com")

    rdap = result.module(ModuleName.RDAP)
    assert rdap is not None
    assert rdap.errors == ("Erro interno: ZeroDivisionError",)


def test_analyze_ip_target() -> None:
    resolver = FakeResolver()
    resolver.add("10.2.0.192.origin.asn.cymru.com", RecordType.TXT, "64500 | 192.0.2.0/24 | ZZ | test | 2020")

    result = build_service(resolver=resolver).analyze_ip("192.0.2.10")

    assert result.dns is None
    assert result.ip is not None
    assert result.ip.addresses[0].notes
    assert result.module(ModuleName.DNS) is not None


def test_entrypoints_validate_target_kind() -> None:
    service = build_service()

    with pytest.raises(InvalidTargetError):
        service.analyze_domain("192.0.2.1")
    with pytest.raises(InvalidTargetError):
        service.analyze_ip("example.com")
    with pytest.raises(InvalidTargetError):
        service.analyze("não é alvo")


@pytest.mark.parametrize(
    ("target", "options"),
    [
        ("example.com", ReconOptions(tls_inspect_invalid=True)),
        ("192.0.2.1", ReconOptions(subdomains=("www.example.com",))),
        ("192.0.2.1", ReconOptions(passive_sources=True)),
        ("example.com", ReconOptions(subdomains=tuple(f"h{index}.example.com" for index in range(51)))),
    ],
)
def test_invalid_option_combinations(target: str, options: ReconOptions) -> None:
    with pytest.raises(ConfigurationError):
        build_service().analyze(target, options)


def test_plan_lists_queries_without_network() -> None:
    resolver = populated_resolver()
    service = full_service(resolver=resolver)

    plan = service.plan("example.com", ReconOptions(tls=True, http=True, passive_sources=True))

    assert resolver.calls == []
    traffic = {query.module: query.traffic for query in plan}
    assert traffic[ModuleName.TLS] is TrafficClass.ACTIVE
    assert traffic[ModuleName.HTTP] is TrafficClass.ACTIVE
    assert traffic[ModuleName.SUBDOMAINS] is TrafficClass.THIRD_PARTY
    assert traffic[ModuleName.DNS] is TrafficClass.PASSIVE


def test_cancelled_token_stops_network_activity() -> None:
    resolver = populated_resolver()
    token = CancellationToken()
    token.cancel()

    result = full_service(resolver=resolver).analyze("example.com", cancellation=token)

    assert result.status is ModuleStatus.CANCELLED
    assert result.cancelled
    assert resolver.calls == []


def test_exhausted_budget_cancels_remaining_work() -> None:
    clock = iter([0.0, 1_000.0, 1_000.0, 1_000.0])
    token = CancellationToken(10, monotonic=lambda: next(clock, 1_000.0))

    result = full_service().analyze("example.com", cancellation=token)

    assert result.status is ModuleStatus.CANCELLED
    assert not result.cancelled


def test_query_limit_is_enforced() -> None:
    resolver = populated_resolver()

    result = full_service(resolver=resolver, config=ReconConfig(max_total_queries=3)).analyze("example.com")

    assert len(resolver.calls) == 3
    assert any("Limite de 3 consultas" in error for error in result.errors)


def test_token_can_be_cancelled_from_another_thread() -> None:
    token = CancellationToken()
    worker = threading.Thread(target=token.cancel)
    worker.start()
    worker.join()

    with pytest.raises(OperationCancelledError):
        token.raise_if_stopped()


def test_config_validation() -> None:
    with pytest.raises(ConfigurationError):
        ReconConfig(query_timeout=0)
    with pytest.raises(ConfigurationError):
        ReconConfig(max_workers=True)
    assert ReconConfig().budget_seconds < 300


def test_public_api_exports() -> None:
    for name in api.__all__:
        assert hasattr(api, name)


def test_create_recon_service_requires_resolver(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("atrox_recon.composition.read_system_resolver", lambda: None)

    with pytest.raises(ConfigurationError):
        api.create_recon_service()
    assert api.create_recon_service(resolver_address="192.0.2.53").resolver == "192.0.2.53"

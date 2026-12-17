from __future__ import annotations

import pytest

from atrox_recon.config.settings import ReconConfig
from atrox_recon.domain.dns import DnsResponse, DnsStatus, RecordType
from atrox_recon.domain.errors import NetworkError, ProtocolError, QueryTimeoutError
from atrox_recon.domain.intel import SubdomainResolution
from atrox_recon.domain.modules import ModuleStatus
from atrox_recon.infrastructure.ct_source import CrtShSource
from atrox_recon.modules.subdomains import USER_SOURCE, collect_subdomains
from tests.fakes import FakeJsonFetcher, FakePassiveSource, FakeResolver, make_context


def resolver() -> FakeResolver:
    fake = FakeResolver()
    fake.add("www.example.com", RecordType.A, "192.0.2.1")
    fake.add("api.example.com", RecordType.AAAA, "2001:db8::2")
    fake.set("velho.example.com", RecordType.A, DnsResponse(DnsStatus.NXDOMAIN))
    fake.set("velho.example.com", RecordType.AAAA, DnsResponse(DnsStatus.NXDOMAIN))
    fake.set("lento.example.com", RecordType.A, QueryTimeoutError("lento"))
    return fake


def test_collects_user_and_passive_names_with_sources() -> None:
    source = FakePassiveSource(["*.api.example.com", "www.example.com", "velho.example.com", "evil.test"])

    with make_context(resolver()) as context:
        outcome = collect_subdomains(
            context,
            [source],
            "example.com",
            ["www.example.com", "mail.example.com", "fora.test"],
            use_passive_sources=True,
        )

    assert outcome.status is ModuleStatus.OK
    assert outcome.data is not None
    entries = {entry.name: entry for entry in outcome.data.entries}
    assert list(entries) == ["mail.example.com", "www.example.com", "api.example.com", "velho.example.com"]
    assert entries["www.example.com"].sources == (USER_SOURCE, "fonte de teste")
    assert entries["www.example.com"].resolution is SubdomainResolution.RESOLVED
    assert entries["api.example.com"].addresses == ("2001:db8::2",)
    assert entries["velho.example.com"].resolution is SubdomainResolution.NOT_FOUND
    assert entries["mail.example.com"].resolution is SubdomainResolution.NO_ADDRESS
    assert outcome.data.discarded_count == 2


def test_passive_source_is_not_called_without_permission() -> None:
    source = FakePassiveSource(["www.example.com"])

    with make_context(resolver()) as context:
        outcome = collect_subdomains(context, [source], "example.com", ["www.example.com"], use_passive_sources=False)

    assert source.calls == []
    assert outcome.data is not None
    assert outcome.data.sources_used == (USER_SOURCE,)


def test_inconclusive_resolution() -> None:
    with make_context(resolver()) as context:
        outcome = collect_subdomains(context, [], "example.com", ["lento.example.com"], use_passive_sources=False)

    assert outcome.data is not None
    assert outcome.data.entries[0].resolution is SubdomainResolution.INCONCLUSIVE


def test_failed_source_without_user_names_fails_module() -> None:
    with make_context(resolver()) as context:
        outcome = collect_subdomains(
            context, [FakePassiveSource(NetworkError("fora do ar"))], "example.com", [], use_passive_sources=True
        )

    assert outcome.status is ModuleStatus.FAILED
    assert "fora do ar" in outcome.errors[0]


def test_failed_source_with_user_names_is_partial() -> None:
    with make_context(resolver()) as context:
        outcome = collect_subdomains(
            context,
            [FakePassiveSource(NetworkError("fora do ar"))],
            "example.com",
            ["www.example.com"],
            use_passive_sources=True,
        )

    assert outcome.status is ModuleStatus.PARTIAL


def test_limits_truncate_and_skip_resolution() -> None:
    names = [f"h{index:02d}.example.com" for index in range(10)]
    config = ReconConfig(max_subdomains=5, max_resolved_subdomains=2)
    fake = resolver()

    with make_context(fake, config=config) as context:
        outcome = collect_subdomains(context, [FakePassiveSource(names)], "example.com", [], use_passive_sources=True)

    assert outcome.data is not None
    assert len(outcome.data.entries) == 5
    assert outcome.data.truncated
    resolutions = [entry.resolution for entry in outcome.data.entries]
    assert resolutions.count(SubdomainResolution.NOT_CHECKED) == 3
    assert len(fake.calls) == 4


def test_crt_sh_source_parses_names() -> None:
    source = CrtShSource(FakeJsonFetcher())
    url = source.location("example.com")
    payload = [
        {"name_value": "www.example.com\n*.example.com", "common_name": "www.example.com"},
        {"name_value": 5},
        "lixo",
    ]
    fetcher = FakeJsonFetcher({url: payload})

    names = CrtShSource(fetcher).collect("example.com", timeout=1, max_bytes=1_000)

    assert url == "https://crt.sh/?q=%25.example.com&output=json"
    assert names == ("www.example.com", "*.example.com")


def test_crt_sh_rejects_unexpected_payload() -> None:
    source = CrtShSource(FakeJsonFetcher())
    fetcher = FakeJsonFetcher({source.location("example.com"): {"erro": 1}})

    with pytest.raises(ProtocolError):
        CrtShSource(fetcher).collect("example.com", timeout=1, max_bytes=1_000)

from __future__ import annotations

from collections.abc import Mapping

from exposure_report.domain.assets import AssetKind
from exposure_report.domain.extraction import Extraction
from exposure_report.domain.findings import FindingCategory
from exposure_report.domain.severity import Severity, SeverityBasis
from exposure_report.readers.registry import default_readers
from tests import samples


def _read(document: Mapping[str, object]) -> Extraction:
    tool = document["tool"]
    assert isinstance(tool, dict)
    return default_readers()[tool["id"]].read(document, 1)


def _values(extraction: Extraction, kind: AssetKind) -> set[str]:
    return {asset.value for asset in extraction.assets if asset.kind is kind}


def test_recon_keeps_declared_severities_and_inventory() -> None:
    extraction = _read(samples.recon())

    assert _values(extraction, AssetKind.DOMAIN) == {
        "example.com",
        "elliott.ns.cloudflare.com",
        "mx.example.com",
        "www.example.com",
    }
    assert _values(extraction, AssetKind.ADDRESS) == {"104.20.23.154", "2606:4700:10::6814:179a"}
    assert _values(extraction, AssetKind.ASN) == {"AS13335"}
    assert _values(extraction, AssetKind.PREFIX) == {"104.20.16.0/20", "104.16.0.0/12"}
    assert _values(extraction, AssetKind.SERVICE) == {"example.com:443/tcp"}
    assert _values(extraction, AssetKind.TECHNOLOGY) == {"nginx/1.18", "PHP"}
    severities = {finding.title: (finding.severity, finding.basis, finding.category) for finding in extraction.findings}
    assert severities["Certificado expirado em 2026-01-01"] == (
        Severity.HIGH,
        SeverityBasis.DECLARED,
        FindingCategory.TLS,
    )
    assert severities["Registros com TTL 0 em: example.com"] == (
        Severity.INFO,
        SeverityBasis.MAPPED,
        FindingCategory.DNS,
    )
    assert "rdap: tempo esgotado" in extraction.section.notes
    assert any("desconhecida" in note for note in extraction.section.notes)


def test_tech_fingerprint_marks_only_exposed_versions() -> None:
    extraction = _read(samples.tech_fingerprint())

    assert _values(extraction, AssetKind.TECHNOLOGY) == {"Cloudflare", "nginx 1.18.0", "x-generator: Gerador 2"}
    assert [(finding.severity, finding.title) for finding in extraction.findings] == [
        (Severity.LOW, "Versão de tecnologia exposta: nginx 1.18.0")
    ]


def test_tech_fingerprint_flags_plain_http() -> None:
    extraction = _read(samples.tech_fingerprint(final_url="http://example.com/"))

    assert "Página final servida em HTTP, sem TLS" in {finding.title for finding in extraction.findings}


def test_asn_explorer_is_inventory_only() -> None:
    extraction = _read(samples.asn_explorer())

    assert extraction.findings == ()
    assert _values(extraction, AssetKind.ASN) == {"AS3333"}
    assert _values(extraction, AssetKind.PREFIX) == {"193.0.0.0/21", "2001:67c:2e8::/48"}
    asn = next(asset for asset in extraction.assets if asset.kind is AssetKind.ASN)
    assert "abuse@ripe.net" in asn.detail
    assert "neighbours: tempo esgotado" in extraction.section.notes


def test_port_inventory_attention_becomes_medium() -> None:
    extraction = _read(samples.port_inventory())

    findings = {finding.asset: finding for finding in extraction.findings}
    assert findings["127.0.0.1:2375/tcp"].severity is Severity.MEDIUM
    assert findings["127.0.0.1:2375/tcp"].basis is SeverityBasis.DECLARED
    assert findings["127.0.0.1:6379/tcp"].severity is Severity.INFO
    assert _values(extraction, AssetKind.SERVICE) == {"127.0.0.1:2375/tcp", "127.0.0.1:6379/tcp"}


def test_network_mapper_hosts_and_services() -> None:
    extraction = _read(samples.network_mapper())

    assert _values(extraction, AssetKind.SERVICE) == {"192.168.1.1:53/tcp", "192.168.1.1:80/tcp"}
    gateway = next(asset for asset in extraction.assets if asset.value == "192.168.1.1")
    assert "gateway padrão" in gateway.detail
    assert "MAC aa:bb:cc:dd:ee:ff" in gateway.detail
    assert {finding.severity for finding in extraction.findings} == {Severity.INFO}
    assert extraction.status == "partial"


def test_url_collector_mapping_is_conservative() -> None:
    extraction = _read(samples.url_collector())

    by_asset = {finding.asset: finding for finding in extraction.findings if finding.asset.startswith("https")}
    assert by_asset["https://example.com/.git/config"].severity is Severity.MEDIUM
    assert by_asset["https://example.com/admin/login?token=***"].severity is Severity.LOW
    assert by_asset["https://example.com/novo"].severity is Severity.INFO
    assert all("não foi verificada" in finding.evidence for finding in by_asset.values())
    titles = {finding.title for finding in extraction.findings}
    assert "Parâmetro com valor sensível em URL: token" in titles
    assert "URLs com usuário e senha embutidos" in titles


def test_metadata_extractor_keeps_declared_levels_and_masks() -> None:
    extraction = _read(samples.metadata_extractor())

    assert _values(extraction, AssetKind.DOCUMENT) == {"foto.jpg", "relatorio.pdf", "grande.docx"}
    levels = {finding.asset: finding.severity for finding in extraction.findings}
    assert levels == {"foto.jpg": Severity.HIGH, "relatorio.pdf": Severity.MEDIUM}
    masked = next(finding for finding in extraction.findings if finding.asset == "relatorio.pdf")
    assert "senha=[REDACTED] token=***" in masked.evidence
    assert any("detalhes omitidos" in note for note in extraction.section.notes)


def test_readers_tolerate_wrong_types() -> None:
    broken = {
        "schema_version": 1,
        "status": "ok",
        "target": ["errado"],
        "hosts": "texto",
        "findings": [1, None, {"severity": 3}],
        "files": {"a": 1},
        "data": [],
        "interesting": [{"url": 5, "reasons": "x"}],
        "technologies": [None],
        "prefixes": {"listed": [{"prefix": None}]},
    }
    for reader in default_readers().values():
        extraction = reader.read({**broken, "tool": {"id": reader.tool_id}}, 1)
        assert extraction.status == "ok"

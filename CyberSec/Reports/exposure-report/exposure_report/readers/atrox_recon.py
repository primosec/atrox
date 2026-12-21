from __future__ import annotations

from collections.abc import Mapping

from exposure_report.domain.assets import Asset, AssetKind
from exposure_report.domain.extraction import Extraction, ToolSection
from exposure_report.domain.findings import Finding, FindingCategory
from exposure_report.domain.severity import Severity, SeverityBasis, declared_severity
from exposure_report.readers.base import FormatReader
from exposure_report.readers.fields import child, integer, joined, mapping, mappings, text, texts

TOOL_ID = "recon.atrox_recon"
TOOL_NAME = "ATROX Recon"
MAX_HIGHLIGHTS = 15
CATEGORIES = {
    "dns": FindingCategory.DNS,
    "rdap": FindingCategory.REGISTRATION,
    "tls": FindingCategory.TLS,
    "http": FindingCategory.WEB,
}
RECOMMENDATIONS = {
    "dns": "Revise os registros DNS e as políticas de e-mail (SPF e DMARC) do domínio.",
    "rdap": "Confira a situação do registro do domínio com o registrador.",
    "tls": "Revise o certificado e a configuração TLS do serviço.",
    "http": "Revise os cabeçalhos e o redirecionamento HTTP do site.",
}
DEFAULT_RECOMMENDATION = "Revise o indício dentro do escopo autorizado."
UNKNOWN_SEVERITY = "severidade desconhecida no JSON, tratada como informativa"


def parse(document: Mapping[str, object], source: int, tool_name: str) -> Extraction:
    target = child(document, "target")
    label = text(target.get("value")) or text(target.get("display"))
    data = child(document, "data")
    assets = [
        *_domain_assets(child(data, "domain"), source),
        *_address_assets(child(data, "ip"), source),
        *_subdomain_assets(child(data, "subdomains"), source),
        *_tls_assets(child(data, "tls"), source),
        *_http_assets(child(data, "http"), source),
    ]
    if text(target.get("kind")) == "domain" and label:
        assets.insert(0, Asset.of(AssetKind.DOMAIN, label, "alvo do ATROX Recon", source))
    findings, unknown = _findings(document, label, source)
    status = text(document.get("status"))
    notes = [*texts(document.get("errors"), 30), *([UNKNOWN_SEVERITY] if unknown else [])]
    section = ToolSection(
        source=source,
        tool_name=tool_name,
        target=label,
        status=status,
        highlights=texts(document.get("summary"), MAX_HIGHLIGHTS),
        notes=tuple(notes),
    )
    return Extraction(label, status, tuple(assets), tuple(findings), section)


def _domain_assets(domain: Mapping[str, object], source: int) -> list[Asset]:
    name = text(domain.get("domain"))
    assets = [Asset.of(AssetKind.ADDRESS, address, f"registro DNS de {name}", source) for address in _addresses(domain)]
    assets.extend(
        Asset.of(AssetKind.DOMAIN, server, f"servidor de nomes de {name}", source)
        for server in texts(domain.get("name_servers"))
    )
    assets.extend(
        Asset.of(AssetKind.DOMAIN, host, f"servidor de e-mail (MX) de {name}", source)
        for host in (_mx_host(entry) for entry in texts(domain.get("mail_exchangers")))
        if host
    )
    return assets


def _addresses(domain: Mapping[str, object]) -> tuple[str, ...]:
    return (*texts(domain.get("ipv4_addresses")), *texts(domain.get("ipv6_addresses")))


def _mx_host(entry: str) -> str:
    parts = entry.rsplit(maxsplit=1)
    host = parts[-1] if parts else ""
    return "" if host in {"", "."} else host


def _address_assets(report: Mapping[str, object], source: int) -> list[Asset]:
    assets: list[Asset] = []
    for entry in mappings(report.get("addresses")):
        address = text(entry.get("address"))
        asn = mapping(entry.get("asn"))
        number = integer(asn.get("number"))
        owner = joined([text(entry.get("organization")), text(entry.get("network_name"))], ", ")
        detail = joined([owner, f"AS{number}" if number is not None else "", text(entry.get("scope"))], ", ")
        assets.append(Asset.of(AssetKind.ADDRESS, address, detail, source))
        if number is not None:
            assets.append(Asset.of(AssetKind.ASN, f"AS{number}", text(asn.get("name")), source))
            prefix = text(asn.get("prefix"))
            if prefix:
                assets.append(Asset.of(AssetKind.PREFIX, prefix, f"anunciado por AS{number}", source))
        assets.extend(
            Asset.of(AssetKind.PREFIX, cidr, f"bloco registrado {text(entry.get('network_name'))}".strip(), source)
            for cidr in texts(entry.get("cidrs"))
        )
    return assets


def _subdomain_assets(report: Mapping[str, object], source: int) -> list[Asset]:
    return [
        Asset.of(
            AssetKind.DOMAIN,
            text(entry.get("name")),
            joined(
                [f"subdomínio ({text(entry.get('resolution'))})", joined(list(texts(entry.get("addresses"))), ", ")]
            ),
            source,
        )
        for entry in mappings(report.get("entries"))
    ]


def _tls_assets(report: Mapping[str, object], source: int) -> list[Asset]:
    host = text(report.get("host"))
    if not host:
        return []
    port = integer(report.get("port")) or 443
    certificate = mapping(report.get("certificate"))
    detail = joined(
        [
            f"TLS {text(report.get('tls_version'))}".strip(),
            "certificado validado" if report.get("verified") is True else "certificado não validado",
            f"válido até {text(certificate.get('not_after'))}" if certificate.get("not_after") else "",
        ],
        ", ",
    )
    return [Asset.of(AssetKind.SERVICE, f"{host}:{port}/tcp", detail, source)]


def _http_assets(report: Mapping[str, object], source: int) -> list[Asset]:
    final_url = text(report.get("final_url"))
    assets = (
        [Asset.of(AssetKind.URL, final_url, "página final do módulo HTTP do ATROX Recon", source)] if final_url else []
    )
    server = text(report.get("server"))
    if server:
        assets.append(Asset.of(AssetKind.TECHNOLOGY, server, "cabeçalho Server", source))
    powered = text(report.get("powered_by"))
    if powered:
        assets.append(Asset.of(AssetKind.TECHNOLOGY, powered, "cabeçalho X-Powered-By", source))
    assets.extend(
        Asset.of(AssetKind.TECHNOLOGY, name, "declarada nos cabeçalhos HTTP", source)
        for name in texts(report.get("technologies"))
    )
    return assets


def _findings(document: Mapping[str, object], target: str, source: int) -> tuple[list[Finding], bool]:
    findings: list[Finding] = []
    unknown = False
    for entry in mappings(document.get("findings")):
        code = text(entry.get("code"), 120)
        severity = declared_severity(text(entry.get("severity")))
        unknown = unknown or severity is None
        family = code.split(".", 1)[0]
        findings.append(
            Finding.of(
                severity or Severity.INFO,
                SeverityBasis.DECLARED if severity else SeverityBasis.MAPPED,
                CATEGORIES.get(family, FindingCategory.OTHER),
                asset=target,
                title=text(entry.get("message")) or code,
                evidence=f"código {code}" if code else "",
                recommendation=RECOMMENDATIONS.get(family, DEFAULT_RECOMMENDATION),
                source=source,
            )
        )
    return findings, unknown


READER = FormatReader(TOOL_ID, TOOL_NAME, parse)

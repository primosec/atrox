from __future__ import annotations

from collections.abc import Mapping

from exposure_report.domain.assets import Asset, AssetKind
from exposure_report.domain.extraction import Extraction, ToolSection
from exposure_report.domain.findings import Finding, FindingCategory
from exposure_report.domain.severity import Severity, SeverityBasis
from exposure_report.readers.base import FormatReader
from exposure_report.readers.fields import child, integer, items, joined, mappings, text, texts

TOOL_ID = "network.network_mapper"
TOOL_NAME = "ATROX Network Mapper"
MARKERS = {"this-computer": "este computador", "default-gateway": "gateway padrão"}
RECOMMENDATION = "Confirme se o serviço deve estar acessível a toda a rede local e restrinja se não for necessário."


def parse(document: Mapping[str, object], source: int, tool_name: str) -> Extraction:
    target = child(document, "target")
    label = text(target.get("value"))
    assets: list[Asset] = []
    findings: list[Finding] = []
    for host in mappings(document.get("hosts")):
        address = text(host.get("address"))
        assets.append(Asset.of(AssetKind.ADDRESS, address, _host_detail(host), source))
        services = texts(host.get("services"))
        for position, port in enumerate(_ports(host)):
            service = services[position] if position < len(services) else str(port)
            endpoint = f"{address}:{port}/tcp"
            assets.append(Asset.of(AssetKind.SERVICE, endpoint, f"{service}, visto pelo Network Mapper", source))
            findings.append(
                Finding.of(
                    Severity.INFO,
                    SeverityBasis.MAPPED,
                    FindingCategory.NETWORK,
                    asset=endpoint,
                    title=f"Serviço acessível na rede: {service} ({port}/tcp)",
                    evidence=f"conexão TCP aceita na porta {port}",
                    recommendation=RECOMMENDATION,
                    source=source,
                )
            )
    status = text(document.get("status"))
    environment = child(document, "environment")
    highlights = (
        f"Redes: {joined(list(texts(target.get('networks'), 10)), ', ')}",
        f"Hosts ativos: {text(document.get('active_hosts'))} (só pelo ARP: {text(document.get('only_arp_hosts'))})",
        f"Gateways padrão: {joined(list(texts(environment.get('default_gateways'), 10)), ', ') or 'nenhum'}",
    )
    section = ToolSection(source, tool_name, label, status, highlights, texts(document.get("observations"), 30))
    return Extraction(label, status, tuple(assets), tuple(findings), section)


def _ports(host: Mapping[str, object]) -> tuple[int, ...]:
    evidence = child(host, "evidence")
    return tuple(port for port in (integer(item) for item in items(evidence.get("open_ports"))) if port is not None)


def _host_detail(host: Mapping[str, object]) -> str:
    markers = [MARKERS.get(marker, marker) for marker in texts(host.get("markers"), 5)]
    mac = text(host.get("mac"))
    return (
        joined(
            [
                *markers,
                text(host.get("hardware_label")) or text(host.get("vendor")),
                f"MAC {mac}" if mac else "",
                text(host.get("name")),
            ],
            ", ",
        )
        or "host ativo no Network Mapper"
    )


READER = FormatReader(TOOL_ID, TOOL_NAME, parse)

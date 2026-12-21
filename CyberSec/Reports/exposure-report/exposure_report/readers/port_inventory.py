from __future__ import annotations

from collections.abc import Mapping

from exposure_report.domain.assets import Asset, AssetKind
from exposure_report.domain.extraction import Extraction, ToolSection
from exposure_report.domain.findings import Finding, FindingCategory
from exposure_report.domain.severity import Severity, SeverityBasis
from exposure_report.readers.base import FormatReader
from exposure_report.readers.fields import child, integer, joined, mappings, text, texts

TOOL_ID = "recon.port_inventory"
TOOL_NAME = "ATROX Port Inventory"
MAX_BANNER = 200
RECOMMENDATION = "Confirme se o serviço precisa estar acessível e restrinja o acesso por firewall ou segmentação."


def parse(document: Mapping[str, object], source: int, tool_name: str) -> Extraction:
    target = child(document, "target")
    label = text(target.get("value"))
    assets: list[Asset] = []
    findings: list[Finding] = []
    for host in mappings(document.get("hosts")):
        address = text(host.get("address"))
        assets.append(Asset.of(AssetKind.ADDRESS, address, "respondeu ao Port Inventory", source))
        for entry in mappings(host.get("open")):
            port = integer(entry.get("port"))
            if port is None:
                continue
            assets.append(Asset.of(AssetKind.SERVICE, f"{address}:{port}/tcp", _service_detail(entry), source))
            findings.append(_finding(address, port, entry, source))
    status = text(document.get("status"))
    connections = child(document, "connections")
    highlights = (
        f"Escopo: {text(child(document, 'plan').get('scope'))}",
        f"Conexões testadas: {text(connections.get('tested'))} de {text(connections.get('planned'))}",
        f"Portas abertas: {text(document.get('open_ports'))}",
    )
    notes = list(texts(document.get("observations"), 30))
    unlisted = integer(document.get("unlisted_open_ports")) or 0
    if unlisted:
        notes.append(f"{unlisted} porta(s) aberta(s) não listada(s) pela ferramenta (limite de listagem)")
    section = ToolSection(source, tool_name, label, status, highlights, tuple(notes))
    return Extraction(label, status, tuple(assets), tuple(findings), section)


def _service_detail(entry: Mapping[str, object]) -> str:
    banner = text(entry.get("banner"), MAX_BANNER)
    return joined([text(entry.get("service")) or "serviço desconhecido", f"banner: {banner}" if banner else ""], ", ")


def _finding(address: str, port: int, entry: Mapping[str, object], source: int) -> Finding:
    service = text(entry.get("service")) or "serviço desconhecido"
    attention = text(entry.get("attention"))
    banner = text(entry.get("banner"), MAX_BANNER)
    evidence = joined(
        [
            f"conexão TCP completa aceita na porta {port}",
            f"ponto de atenção: {attention}" if attention else "",
            f"banner: {banner}" if banner else "",
        ]
    )
    return Finding.of(
        Severity.MEDIUM if attention else Severity.INFO,
        SeverityBasis.DECLARED if attention else SeverityBasis.MAPPED,
        FindingCategory.SERVICE,
        asset=f"{address}:{port}/tcp",
        title=f"Porta {port}/tcp aberta: {service}",
        evidence=evidence,
        recommendation=RECOMMENDATION,
        source=source,
    )


READER = FormatReader(TOOL_ID, TOOL_NAME, parse)

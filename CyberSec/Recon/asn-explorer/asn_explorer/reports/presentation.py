from __future__ import annotations

from datetime import datetime

from asn_explorer.domain.asn import asdot, format_asn
from asn_explorer.domain.registry import RegistryRecord
from asn_explorer.domain.routing import AnnouncedPrefix, Neighbour, NeighbourPosition, NeighbourReport, PrefixReport

THOUSANDS = "."
AUTHORIZATION = "Consultas somente a fontes públicas; o alvo não é contatado. Use em pesquisa legítima e autorizada."
NEIGHBOUR_CAVEAT = (
    "Posição e força vêm dos caminhos BGP coletados pelo RIPE RIS: indício de relação, não contrato confirmado."
)


def number(value: int) -> str:
    return f"{value:,}".replace(",", THOUSANDS)


def date(value: datetime | None) -> str:
    return value.date().isoformat() if value is not None else ""


def asn_label(value: int) -> str:
    dotted = asdot(value)
    return format_asn(value) if dotted == str(value) else f"{format_asn(value)} (asdot {dotted})"


def asn_range(record: RegistryRecord) -> str:
    if not record.covers_range or record.first_asn is None or record.last_asn is None:
        return ""
    return f"{format_asn(record.first_asn)} a {format_asn(record.last_asn)}"


def yes_no(value: bool | None) -> str:
    if value is None:
        return "não informado"
    return "sim" if value else "não"


def prefix_summary(report: PrefixReport) -> str:
    return f"{number(len(report.ipv4))} IPv4, {number(len(report.ipv6))} IPv6"


def address_summary(report: PrefixReport) -> str:
    parts = []
    if report.ipv4:
        parts.append(f"{number(report.ipv4_addresses)} endereços IPv4")
    if report.ipv6:
        parts.append(f"{number(report.ipv6_slash48)} blocos IPv6 /48")
    return ", ".join(parts) or "nenhum"


def neighbour_summary(report: NeighbourReport) -> str:
    left = report.count(NeighbourPosition.LEFT)
    right = report.count(NeighbourPosition.RIGHT)
    uncertain = report.count(NeighbourPosition.UNCERTAIN)
    return f"{number(left)} à esquerda, {number(right)} à direita, {number(uncertain)} incertos"


def neighbour_detail(neighbour: Neighbour) -> str:
    peers = f"pares RIS: {number(neighbour.ipv4_peers)} IPv4, {number(neighbour.ipv6_peers)} IPv6"
    return f"{neighbour.position.label}; força {number(neighbour.power)}; {peers}"


def period(start: str, end: str) -> str:
    if start and end:
        return f"{start} a {end}"
    return start or end


def prefix_label(prefix: AnnouncedPrefix) -> str:
    return prefix.text if prefix.active else f"{prefix.text} (retirado no período)"

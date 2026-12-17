from __future__ import annotations

import ipaddress
from collections.abc import Sequence
from dataclasses import dataclass, replace

from atrox_recon.application.context import RunContext
from atrox_recon.application.outcome import ModuleOutcome, status_for
from atrox_recon.application.ports import JsonFetcher, RdapDirectory
from atrox_recon.domain.dns import RecordType
from atrox_recon.domain.errors import NetworkError, QueryLimitExceededError
from atrox_recon.domain.intel import AsnInfo, IpInfo, IpReport
from atrox_recon.domain.modules import SourceRef
from atrox_recon.modules.rdap_parsing import (
    as_list,
    as_mapping,
    as_text,
    entities_with_role,
    entity_name,
    is_redacted,
)

CYMRU_ORIGIN_V4 = "origin.asn.cymru.com"
CYMRU_ORIGIN_V6 = "origin6.asn.cymru.com"
CYMRU_NAMES = "asn.cymru.com"
CYMRU_SOURCE = SourceRef("Team Cymru IP-to-ASN (consulta DNS)", CYMRU_NAMES)
RIR_SOURCE_NAME = "Servidor RDAP do registro regional (RIR)"
NOT_GLOBAL_NOTE = "Endereço não roteável publicamente: RDAP e ASN não consultados"
ORIGIN_FIELDS = 3
NAME_FIELDS = 5
ORGANIZATION_ROLES = ("registrant", "administrative", "technical")


@dataclass(frozen=True, slots=True)
class AddressOutcome:
    info: IpInfo
    errors: tuple[str, ...]
    sources: tuple[SourceRef, ...]


def analyze_addresses(
    context: RunContext,
    directory: RdapDirectory,
    fetcher: JsonFetcher,
    addresses: Sequence[str],
) -> ModuleOutcome[IpReport]:
    unique = tuple(dict.fromkeys(addresses))
    selected = unique[: context.config.max_ip_lookups]
    outcomes = context.gather(lambda address: analyze_address(context, directory, fetcher, address), selected)
    failures = sum(1 for outcome in outcomes if outcome.errors)
    not_queried = unique[len(selected) :]
    note = f"{len(not_queried)} endereço(s) além do limite não foram consultados" if not_queried else ""
    return ModuleOutcome(
        data=IpReport(tuple(outcome.info for outcome in outcomes), not_queried),
        status=status_for(len(outcomes) - failures, failures),
        errors=tuple(error for outcome in outcomes for error in outcome.errors),
        sources=tuple(dict.fromkeys(source for outcome in outcomes for source in outcome.sources)),
        note=note,
    )


def analyze_address(
    context: RunContext, directory: RdapDirectory, fetcher: JsonFetcher, address: str
) -> AddressOutcome:
    ip = ipaddress.ip_address(address)
    info = IpInfo(address=str(ip), version=ip.version, scope=address_scope(ip), is_global=ip.is_global)
    if not ip.is_global:
        return AddressOutcome(replace(info, notes=(NOT_GLOBAL_NOTE,)), (), ())
    errors: list[str] = []
    sources: list[SourceRef] = []
    try:
        info = _with_rdap(context, directory, fetcher, info, sources)
    except (NetworkError, QueryLimitExceededError) as error:
        errors.append(f"RDAP de {info.address}: {error}")
    asn, asn_error = lookup_asn(context, ip)
    if asn_error:
        errors.append(f"ASN de {info.address}: {asn_error}")
    sources.append(CYMRU_SOURCE)
    return AddressOutcome(replace(info, asn=asn), tuple(errors), tuple(sources))


def address_scope(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> str:
    checks = (
        (ip.is_loopback, "loopback"),
        (ip.is_link_local, "link-local"),
        (ip.is_multicast, "multicast"),
        (ip.is_private, "privado ou reservado"),
        (ip.is_reserved, "reservado"),
        (ip.is_unspecified, "não especificado"),
        (ip.is_global, "público"),
    )
    return next((label for matches, label in checks if matches), "não global")


def lookup_asn(context: RunContext, ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> tuple[AsnInfo | None, str]:
    origin = context.resolve(cymru_origin_name(ip), RecordType.TXT)
    if not origin.status.is_conclusive:
        return None, origin.status.label
    asn = next((parsed for parsed in (parse_origin(value) for value in origin.values()) if parsed), None)
    if asn is None:
        return None, ""
    names = context.resolve(f"AS{asn.number}.{CYMRU_NAMES}", RecordType.TXT)
    name = next((parsed for parsed in (parse_as_name(value) for value in names.values()) if parsed), "")
    return replace(asn, name=name), ""


def cymru_origin_name(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> str:
    if ip.version == 4:
        return ".".join(reversed(str(ip).split("."))) + "." + CYMRU_ORIGIN_V4
    nibbles = ip.exploded.replace(":", "")
    return ".".join(reversed(nibbles)) + "." + CYMRU_ORIGIN_V6


def parse_origin(value: str) -> AsnInfo | None:
    fields = [field.strip() for field in value.split("|")]
    if len(fields) < ORIGIN_FIELDS:
        return None
    numbers = fields[0].split()
    if not numbers or not numbers[0].isdigit():
        return None
    return AsnInfo(
        number=int(numbers[0]),
        prefix=fields[1],
        country=fields[2],
        registry=fields[3] if len(fields) > ORIGIN_FIELDS else "",
    )


def parse_as_name(value: str) -> str:
    fields = [field.strip() for field in value.split("|")]
    if len(fields) < NAME_FIELDS:
        return ""
    return fields[NAME_FIELDS - 1]


def parse_ip_network(payload: object, info: IpInfo, url: str) -> IpInfo:
    document = as_mapping(payload)
    start = as_text(document.get("startAddress"))
    end = as_text(document.get("endAddress"))
    organization = ""
    for role in ORGANIZATION_ROLES:
        candidates = [entity_name(entity) for entity in entities_with_role(document, role)]
        organization = next((name for name in candidates if name and not is_redacted(name)), "")
        if organization:
            break
    return replace(
        info,
        network_name=as_text(document.get("name")),
        network_handle=as_text(document.get("handle")),
        network_range=f"{start} - {end}" if start and end else "",
        cidrs=_cidrs(document.get("cidr0_cidrs")),
        country=as_text(document.get("country")),
        organization=organization,
        rdap_url=url,
    )


def _with_rdap(
    context: RunContext,
    directory: RdapDirectory,
    fetcher: JsonFetcher,
    info: IpInfo,
    sources: list[SourceRef],
) -> IpInfo:
    context.consume_query()
    url = directory.ip_url(info.address, timeout=context.query_timeout())
    if url is None:
        return replace(info, notes=("Nenhum servidor RDAP conhecido para este bloco",))
    sources.append(SourceRef(RIR_SOURCE_NAME, url))
    context.consume_query()
    payload = fetcher.fetch_json(url, timeout=context.query_timeout(), max_bytes=context.config.max_json_bytes)
    return parse_ip_network(payload, info, url)


def _cidrs(raw: object) -> tuple[str, ...]:
    cidrs: list[str] = []
    for item in as_list(raw):
        entry = as_mapping(item)
        prefix = as_text(entry.get("v4prefix")) or as_text(entry.get("v6prefix"))
        length = entry.get("length")
        if prefix and isinstance(length, int) and not isinstance(length, bool):
            cidrs.append(f"{prefix}/{length}")
    return tuple(cidrs)

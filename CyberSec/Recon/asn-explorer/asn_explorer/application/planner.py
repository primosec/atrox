from __future__ import annotations

from asn_explorer.application.options import ExplorerOptions
from asn_explorer.application.ports import RegistrySource, RoutingSource
from asn_explorer.domain.errors import InvalidOptionError
from asn_explorer.domain.result import PlannedQuery, Section
from asn_explorer.domain.target import ExplorationTarget, TargetKind

ROUTING_SOURCE = "RIPEstat (RIPE NCC)"
ORIGIN_PLACEHOLDER = "ASN de origem"
ROUTING_SECTIONS = (Section.OVERVIEW, Section.PREFIXES, Section.NEIGHBOURS)
DESCRIPTIONS = {
    Section.ORIGIN: "ASN de origem e prefixo do endereço no BGP",
    Section.OVERVIEW: "detentor e situação do anúncio no BGP",
    Section.PREFIXES: "prefixos IPv4 e IPv6 anunciados nas últimas duas semanas",
    Section.NEIGHBOURS: "vizinhos observados nos caminhos BGP coletados pelo RIPE RIS",
}


def build_plan(
    target: ExplorationTarget,
    options: ExplorerOptions,
    registry: RegistrySource,
    routing: RoutingSource,
) -> tuple[PlannedQuery, ...]:
    if target.kind is TargetKind.IP and not options.include_routing:
        raise InvalidOptionError(
            "Para alvo IP o ASN de origem vem do RIPEstat: remova --registry-only ou informe o ASN"
        )
    resource = str(target.asn) if target.asn is not None else ""
    plan: list[PlannedQuery] = []
    if target.kind is TargetKind.IP:
        plan.append(_routing(Section.ORIGIN, routing.url_for(Section.ORIGIN, target.address)))
    autnum = f"autnum/{resource}" if resource else f"autnum/<{ORIGIN_PLACEHOLDER}>"
    plan.extend(
        (
            PlannedQuery(
                Section.REGISTRY,
                "IANA",
                registry.directory_url,
                "diretório RDAP de ASN, indica o registro regional responsável",
            ),
            PlannedQuery(
                Section.REGISTRY,
                "RDAP do registro regional (RIR)",
                f"servidor indicado pela IANA, caminho {autnum}",
                "registro do ASN: nome, organização, país, datas e contato de abuso",
            ),
        )
    )
    if options.include_routing:
        for section in ROUTING_SECTIONS:
            destination = (
                routing.url_for(section, resource)
                if resource
                else f"{routing.endpoint(section)} para o {ORIGIN_PLACEHOLDER}"
            )
            plan.append(_routing(section, destination))
    return tuple(plan)


def _routing(section: Section, destination: str) -> PlannedQuery:
    return PlannedQuery(section, ROUTING_SOURCE, destination, DESCRIPTIONS[section])

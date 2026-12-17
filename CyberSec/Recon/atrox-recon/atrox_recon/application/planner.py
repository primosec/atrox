from __future__ import annotations

from collections.abc import Sequence

from atrox_recon.application.options import ReconOptions
from atrox_recon.application.ports import PassiveSubdomainSource
from atrox_recon.config.settings import ReconConfig
from atrox_recon.domain.modules import ModuleName, PlannedQuery, TrafficClass
from atrox_recon.domain.target import Target, estimate_registrable_domain, top_level_domain

LOCAL_DESTINATION = "nenhum"


def build_plan(
    target: Target,
    options: ReconOptions,
    *,
    resolver: str,
    rdap_bootstrap: str,
    passive_sources: Sequence[PassiveSubdomainSource],
    config: ReconConfig,
) -> tuple[PlannedQuery, ...]:
    plan = [
        PlannedQuery(
            ModuleName.DOMAIN,
            TrafficClass.LOCAL,
            LOCAL_DESTINATION,
            f"Validação e normalização do alvo {target.value} ({target.kind.label})",
        )
    ]
    if target.is_domain:
        plan.extend(
            _domain_queries(
                target.value,
                options,
                resolver=resolver,
                rdap_bootstrap=rdap_bootstrap,
                passive_sources=passive_sources,
                config=config,
            )
        )
    if options.ip:
        scope = target.value if target.is_ip else f"até {config.max_ip_lookups} endereço(s) obtidos no DNS"
        plan.append(
            PlannedQuery(
                ModuleName.IP,
                TrafficClass.THIRD_PARTY,
                f"{rdap_bootstrap}, servidor RDAP do RIR e asn.cymru.com via {resolver}",
                f"Rede, organização e ASN de {scope}",
            )
        )
    if options.tls:
        extra = "; um segundo handshake sem validação se a validação falhar" if options.tls_inspect_invalid else ""
        plan.append(
            PlannedQuery(
                ModuleName.TLS,
                TrafficClass.ACTIVE,
                f"{target.url_host}:{config.tls_port}",
                f"Handshake TLS com validação do certificado{extra}",
            )
        )
    if options.http:
        scope = target.value if target.is_ip else estimate_registrable_domain(target.value)
        plan.append(
            PlannedQuery(
                ModuleName.HTTP,
                TrafficClass.ACTIVE,
                f"https://{target.url_host}/ e http://{target.url_host}/",
                f"Requisição HEAD (GET limitado se HEAD não for aceito), até {config.max_redirects} "
                f"redirecionamento(s) dentro de {scope}",
            )
        )
    return tuple(plan)


def _domain_queries(
    domain: str,
    options: ReconOptions,
    *,
    resolver: str,
    rdap_bootstrap: str,
    passive_sources: Sequence[PassiveSubdomainSource],
    config: ReconConfig,
) -> list[PlannedQuery]:
    queries: list[PlannedQuery] = []
    if options.dns:
        queries.append(
            PlannedQuery(
                ModuleName.DNS,
                TrafficClass.PASSIVE,
                resolver,
                f"Registros A, AAAA, CNAME, MX, NS, TXT e SOA de {domain}, TXT de _dmarc.{domain} e endereços "
                f"de até {config.max_auxiliary_hosts} servidor(es) MX e NS",
            )
        )
    if options.rdap:
        queries.append(
            PlannedQuery(
                ModuleName.RDAP,
                TrafficClass.THIRD_PARTY,
                f"{rdap_bootstrap} e servidor RDAP do TLD .{top_level_domain(domain)}",
                f"Dados públicos de registro de {estimate_registrable_domain(domain)}",
            )
        )
    if options.subdomains:
        queries.append(
            PlannedQuery(
                ModuleName.SUBDOMAINS,
                TrafficClass.PASSIVE,
                resolver,
                f"Resolução A e AAAA de {len(options.subdomains)} subdomínio(s) informado(s)",
            )
        )
    if options.passive_sources:
        queries.extend(
            PlannedQuery(
                ModuleName.SUBDOMAINS,
                TrafficClass.THIRD_PARTY,
                source.location(domain),
                f"Nomes sob {domain} em {source.name}; resolução de até {config.max_resolved_subdomains} nome(s) "
                f"via {resolver}",
            )
            for source in passive_sources
        )
    return queries

from __future__ import annotations

from dataclasses import replace

from atrox_recon.application.outcome import ModuleOutcome
from atrox_recon.domain.dns import RecordType
from atrox_recon.domain.intel import DnsReport, DomainIntel
from atrox_recon.domain.modules import ModuleStatus, SourceRef
from atrox_recon.domain.target import Target, estimate_registrable_domain
from atrox_recon.modules.dns_mapper import DMARC_PREFIX, DMARC_TAG, SPF_TAG, starts_with_tag
from atrox_recon.modules.subdomain_names import split_candidates

LOCAL_SOURCE = SourceRef("Validação e normalização local", "sem rede")
WITHOUT_DNS_NOTE = "Registros DNS não consultados nesta análise"
PUBLIC_SUFFIX_NOTE = "Domínio principal estimado sem a Public Suffix List; confira sufixos de vários níveis"


def build_domain_intel(
    target: Target, dns: DnsReport | None, user_subdomains: tuple[str, ...]
) -> ModuleOutcome[DomainIntel]:
    domain = target.value
    registrable = estimate_registrable_domain(domain)
    intel = DomainIntel(
        domain=domain,
        unicode_domain=target.display,
        registrable_domain=registrable,
        is_subdomain=domain != registrable,
        user_subdomains=split_candidates(domain, user_subdomains).valid,
    )
    if dns is None:
        return ModuleOutcome(intel, ModuleStatus.OK, sources=(LOCAL_SOURCE,), note=WITHOUT_DNS_NOTE)
    txt_records = dns.values(domain, RecordType.TXT)
    enriched = replace(
        intel,
        ipv4_addresses=dns.addresses(domain, RecordType.A),
        ipv6_addresses=dns.addresses(domain, RecordType.AAAA),
        canonical_names=dns.values(domain, RecordType.CNAME),
        name_servers=dns.values(domain, RecordType.NS),
        mail_exchangers=dns.values(domain, RecordType.MX),
        txt_records=txt_records,
        spf_records=tuple(value for value in txt_records if starts_with_tag(value, SPF_TAG)),
        dmarc_records=tuple(
            value for value in dns.values(DMARC_PREFIX + domain, RecordType.TXT) if starts_with_tag(value, DMARC_TAG)
        ),
        start_of_authority=next(iter(dns.values(domain, RecordType.SOA)), ""),
    )
    note = PUBLIC_SUFFIX_NOTE if enriched.is_subdomain else ""
    return ModuleOutcome(enriched, ModuleStatus.OK, sources=(LOCAL_SOURCE,), note=note)

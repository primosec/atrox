from __future__ import annotations

from datetime import datetime, timedelta

from atrox_recon.application.context import RunContext
from atrox_recon.application.outcome import ModuleOutcome
from atrox_recon.application.ports import JsonFetcher, RdapDirectory
from atrox_recon.domain.errors import ResourceNotFoundError
from atrox_recon.domain.findings import Finding, Severity
from atrox_recon.domain.intel import RdapDomainInfo
from atrox_recon.domain.modules import ModuleStatus, SourceRef
from atrox_recon.domain.target import top_level_domain
from atrox_recon.modules.rdap_parsing import (
    as_list,
    as_mapping,
    as_text,
    entities_with_role,
    entity_name,
    event_date,
    is_redacted,
    text_list,
    vcard_field,
)

BOOTSTRAP_SOURCE_NAME = "Bootstrap RDAP da IANA"
REGISTRY_SOURCE_NAME = "Servidor RDAP do registro"
HOLD_MARKER = "hold"
DELETION_MARKERS = ("redemption period", "pending delete")
IANA_REGISTRAR_ID = "iana registrar id"


def lookup_registration(
    context: RunContext,
    directory: RdapDirectory,
    fetcher: JsonFetcher,
    domain: str,
) -> ModuleOutcome[RdapDomainInfo]:
    sources = [SourceRef(BOOTSTRAP_SOURCE_NAME, directory.bootstrap_location)]
    context.consume_query()
    url = directory.domain_url(domain, timeout=context.query_timeout())
    if url is None:
        return ModuleOutcome(
            None,
            ModuleStatus.SKIPPED,
            sources=tuple(sources),
            note=(
                f"O TLD .{top_level_domain(domain)} não publica serviço RDAP; "
                "consulta WHOIS na porta 43 não faz parte desta versão"
            ),
        )
    sources.append(SourceRef(REGISTRY_SOURCE_NAME, url))
    context.consume_query()
    try:
        payload = fetcher.fetch_json(url, timeout=context.query_timeout(), max_bytes=context.config.max_json_bytes)
    except ResourceNotFoundError:
        return ModuleOutcome(
            None,
            ModuleStatus.OK,
            findings=(
                Finding(Severity.INFO, "rdap.not_found", f"{domain} não consta no RDAP; pode não estar registrado"),
            ),
            sources=tuple(sources),
        )
    info = parse_domain_registration(payload, domain, url)
    findings = registration_findings(
        info,
        context.now(),
        expiring_days=context.config.expiring_domain_days,
        recent_days=context.config.recent_registration_days,
    )
    return ModuleOutcome(info, ModuleStatus.OK, findings=findings, sources=tuple(sources))


def parse_domain_registration(payload: object, domain: str, url: str) -> RdapDomainInfo:
    document = as_mapping(payload)
    registrar = next(iter(entities_with_role(document, "registrar")), {})
    registrant = next(iter(entities_with_role(document, "registrant")), {})
    registrant_name = entity_name(registrant) if registrant else ""
    disclosed = bool(registrant_name) and not is_redacted(registrant_name)
    secure_dns = as_mapping(document.get("secureDNS"))
    signed = secure_dns.get("delegationSigned")
    return RdapDomainInfo(
        query_name=domain,
        source_url=url,
        handle=as_text(document.get("handle")),
        ldh_name=as_text(document.get("ldhName")).lower(),
        registrar=vcard_field(registrar, "fn") if registrar else "",
        registrar_iana_id=_iana_id(registrar) if registrar else "",
        registered_at=event_date(document, "registration"),
        expires_at=event_date(document, "expiration"),
        updated_at=event_date(document, "last changed"),
        statuses=text_list(document.get("status")),
        name_servers=tuple(
            as_text(as_mapping(item).get("ldhName")).lower() for item in as_list(document.get("nameservers"))
        ),
        registrant_organization=registrant_name if disclosed else "",
        registrant_disclosed=disclosed,
        delegation_signed=signed if isinstance(signed, bool) else None,
    )


def registration_findings(
    info: RdapDomainInfo,
    now: datetime,
    *,
    expiring_days: int,
    recent_days: int,
) -> tuple[Finding, ...]:
    findings: list[Finding] = []
    if info.expires_at is not None:
        if info.expires_at <= now:
            findings.append(Finding(Severity.HIGH, "rdap.expired", f"Registro expirado em {info.expires_at:%Y-%m-%d}"))
        elif info.expires_at - now <= timedelta(days=expiring_days):
            findings.append(Finding(Severity.MEDIUM, "rdap.expiring", f"Registro expira em {info.expires_at:%Y-%m-%d}"))
    if info.registered_at is not None and now - info.registered_at <= timedelta(days=recent_days):
        findings.append(
            Finding(Severity.INFO, "rdap.recent", f"Domínio registrado recentemente ({info.registered_at:%Y-%m-%d})")
        )
    statuses = [status.lower() for status in info.statuses]
    if any(HOLD_MARKER in status for status in statuses):
        findings.append(Finding(Severity.MEDIUM, "rdap.hold", "Domínio em estado hold: não é publicado no DNS"))
    if any(marker in status for status in statuses for marker in DELETION_MARKERS):
        findings.append(Finding(Severity.HIGH, "rdap.deletion", "Domínio em processo de exclusão no registro"))
    if info.delegation_signed is False:
        findings.append(Finding(Severity.LOW, "rdap.no_dnssec", "DNSSEC não está habilitado na delegação"))
    return tuple(findings)


def _iana_id(entity: object) -> str:
    for item in as_list(as_mapping(entity).get("publicIds")):
        public_id = as_mapping(item)
        if as_text(public_id.get("type")).lower() == IANA_REGISTRAR_ID:
            return as_text(public_id.get("identifier"))
    return ""

from __future__ import annotations

from atrox_recon.application.context import RunContext
from atrox_recon.application.outcome import ModuleOutcome, status_for
from atrox_recon.domain.dns import ADDRESS_RECORD_TYPES, DnsAnswer, DnsStatus, RecordType
from atrox_recon.domain.findings import Finding, Severity
from atrox_recon.domain.intel import DnsReport
from atrox_recon.domain.modules import SourceRef
from atrox_recon.domain.target import estimate_registrable_domain

APEX_RECORD_TYPES = (
    RecordType.A,
    RecordType.AAAA,
    RecordType.CNAME,
    RecordType.MX,
    RecordType.NS,
    RecordType.TXT,
    RecordType.SOA,
)
DMARC_PREFIX = "_dmarc."
SPF_TAG = "v=spf1"
DMARC_TAG = "v=dmarc1"
NULL_MX_HOST = "."
SOURCE_NAME = "Resolvedor DNS configurado"


def map_dns(context: RunContext, domain: str) -> ModuleOutcome[DnsReport]:
    queries = [(domain, rtype) for rtype in APEX_RECORD_TYPES]
    queries.append((DMARC_PREFIX + domain, RecordType.TXT))
    answers = context.resolve_all(queries)
    hosts = service_hosts(domain, answers, context.config.max_auxiliary_hosts)
    auxiliary = context.resolve_all([(host, rtype) for host in hosts for rtype in ADDRESS_RECORD_TYPES])
    report = DnsReport(context.resolver_server, answers, auxiliary)
    failures = [answer for answer in answers if not answer.status.is_conclusive]
    errors = tuple(answer.describe_failure for answer in (*answers, *auxiliary) if not answer.status.is_conclusive)
    return ModuleOutcome(
        data=report,
        status=status_for(len(answers) - len(failures), len(failures)),
        findings=inspect_dns(domain, report),
        errors=errors,
        sources=(SourceRef(SOURCE_NAME, context.resolver_server),),
    )


def service_hosts(domain: str, answers: tuple[DnsAnswer, ...], limit: int) -> tuple[str, ...]:
    hosts: list[str] = []
    for answer in answers:
        if answer.name != domain:
            continue
        if answer.rtype is RecordType.MX:
            hosts.extend(mail_host(value) for value in answer.values())
        elif answer.rtype is RecordType.NS:
            hosts.extend(answer.values())
    unique = [host for host in dict.fromkeys(hosts) if host and host != NULL_MX_HOST]
    return tuple(unique[:limit])


def mail_host(value: str) -> str:
    parts = value.split(maxsplit=1)
    return parts[1] if len(parts) == 2 else NULL_MX_HOST


def inspect_dns(domain: str, report: DnsReport) -> tuple[Finding, ...]:
    apex_answers = [answer for answer in report.answers if answer.name == domain]
    if apex_answers and all(answer.status is DnsStatus.NXDOMAIN for answer in apex_answers):
        return (Finding(Severity.MEDIUM, "dns.nxdomain", f"{domain} não existe no DNS (NXDOMAIN)"),)
    findings: list[Finding] = []
    findings.extend(_cname_conflicts(domain, report))
    findings.extend(_zero_ttl(report))
    findings.extend(_name_server_findings(domain, report))
    findings.extend(_host_findings(domain, report))
    findings.extend(_spf_findings(domain, report))
    findings.extend(_dmarc_findings(domain, report))
    return tuple(findings)


def _cname_conflicts(domain: str, report: DnsReport) -> list[Finding]:
    owned_types = {record.rtype for answer in report.answers for record in answer.records if record.name == domain}
    if RecordType.CNAME in owned_types and owned_types - {RecordType.CNAME}:
        others = ", ".join(sorted(rtype.value for rtype in owned_types - {RecordType.CNAME}))
        return [
            Finding(
                Severity.MEDIUM,
                "dns.cname_conflict",
                f"{domain} tem CNAME junto com outros registros ({others}), o que viola a RFC 1034",
            )
        ]
    return []


def _zero_ttl(report: DnsReport) -> list[Finding]:
    names = sorted({record.name for answer in report.answers for record in answer.records if record.ttl == 0})
    if not names:
        return []
    return [Finding(Severity.LOW, "dns.zero_ttl", f"Registros com TTL 0 em: {', '.join(names)}")]


def _name_server_findings(domain: str, report: DnsReport) -> list[Finding]:
    answer = report.answer(domain, RecordType.NS)
    if answer is None or answer.status is not DnsStatus.NOERROR:
        return []
    servers = answer.values()
    if len(servers) == 1:
        return [Finding(Severity.LOW, "dns.single_ns", f"Apenas um servidor de nomes ({servers[0]}): sem redundância")]
    return []


def _host_findings(domain: str, report: DnsReport) -> list[Finding]:
    findings: list[Finding] = []
    roles = [("MX", mail_host(value)) for value in report.values(domain, RecordType.MX)]
    roles.extend(("NS", host) for host in report.values(domain, RecordType.NS))
    for role, host in roles:
        answers = [report.answer(host, rtype) for rtype in ADDRESS_RECORD_TYPES]
        present = [answer for answer in answers if answer is not None]
        if not present or host == NULL_MX_HOST:
            continue
        if any(answer.owned(RecordType.CNAME) for answer in present):
            findings.append(Finding(Severity.LOW, "dns.host_cname", f"O servidor {role} {host} é um CNAME (RFC 2181)"))
        conclusive = all(answer.status.is_conclusive for answer in present) and len(present) == len(answers)
        if conclusive and not any(answer.addresses for answer in present):
            findings.append(
                Finding(Severity.MEDIUM, "dns.host_without_address", f"O servidor {role} {host} não tem endereço IP")
            )
    return findings


def _has_mail(domain: str, report: DnsReport) -> bool:
    return any(mail_host(value) != NULL_MX_HOST for value in report.values(domain, RecordType.MX))


def _expects_mail_policy(domain: str, report: DnsReport) -> tuple[bool, Severity]:
    has_mail = _has_mail(domain, report)
    is_registrable = estimate_registrable_domain(domain) == domain
    return has_mail or is_registrable, Severity.MEDIUM if has_mail else Severity.LOW


def _spf_findings(domain: str, report: DnsReport) -> list[Finding]:
    answer = report.answer(domain, RecordType.TXT)
    if answer is None or not answer.status.is_conclusive:
        return []
    records = [value for value in answer.values() if starts_with_tag(value, SPF_TAG)]
    expected, severity = _expects_mail_policy(domain, report)
    if not records:
        return [Finding(severity, "dns.spf_missing", "Nenhum registro SPF publicado")] if expected else []
    findings: list[Finding] = []
    if len(records) > 1:
        findings.append(
            Finding(Severity.MEDIUM, "dns.spf_multiple", "Mais de um registro SPF; a RFC 7208 exige um único")
        )
    for record in records:
        mechanisms = record.lower().split()
        if "+all" in mechanisms or "all" in mechanisms:
            findings.append(Finding(Severity.HIGH, "dns.spf_pass_all", "O SPF autoriza qualquer remetente (+all)"))
        elif "?all" in mechanisms:
            findings.append(Finding(Severity.LOW, "dns.spf_neutral", "O SPF termina em ?all (neutro)"))
    return findings


def _dmarc_findings(domain: str, report: DnsReport) -> list[Finding]:
    answer = report.answer(DMARC_PREFIX + domain, RecordType.TXT)
    if answer is None or not answer.status.is_conclusive:
        return []
    records = [value for value in answer.values() if starts_with_tag(value, DMARC_TAG)]
    expected, severity = _expects_mail_policy(domain, report)
    if not records:
        if not expected:
            return []
        return [Finding(severity, "dns.dmarc_missing", f"Nenhum registro DMARC em {DMARC_PREFIX}{domain}")]
    policy = _dmarc_policy(records[0])
    if policy == "none":
        return [Finding(Severity.LOW, "dns.dmarc_none", "A política DMARC é p=none: apenas monitora, não bloqueia")]
    return []


def _dmarc_policy(record: str) -> str:
    for part in record.split(";"):
        key, _, value = part.strip().partition("=")
        if key.strip().lower() == "p":
            return value.strip().lower()
    return ""


def starts_with_tag(value: str, tag: str) -> bool:
    lowered = value.strip().lower()
    return lowered == tag or lowered.startswith((tag + " ", tag + ";"))

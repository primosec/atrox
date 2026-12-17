from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from atrox_recon import TOOL_NAME
from atrox_recon.domain.findings import Severity
from atrox_recon.domain.intel import DnsReport, HttpReport, IpReport, RdapDomainInfo, SubdomainReport, TlsReport
from atrox_recon.domain.result import ReconResult
from atrox_recon.reports.summary import technical_summary

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S UTC"
DATE_FORMAT = "%Y-%m-%d"
NOT_AVAILABLE = "não disponível"
EMPTY_LIST = "nenhum"


@dataclass(frozen=True, slots=True)
class Row:
    label: str
    value: str
    severity: Severity | None = None


@dataclass(frozen=True, slots=True)
class Section:
    title: str
    rows: tuple[Row, ...]


def report_title(result: ReconResult) -> str:
    return f"{TOOL_NAME} {result.tool_version} | Relatório de reconhecimento de {result.target.display}"


def build_sections(result: ReconResult) -> tuple[Section, ...]:
    sections = [
        _identification(result),
        Section("Resumo técnico", tuple(Row("", line) for line in technical_summary(result))),
        _modules(result),
        Section(
            "Alertas",
            tuple(Row(finding.code, finding.message, finding.severity) for finding in result.findings),
        ),
    ]
    if result.domain is not None:
        sections.append(_domain(result))
    if result.dns is not None:
        sections.append(_dns(result.dns))
    if result.rdap is not None:
        sections.append(_rdap(result.rdap))
    if result.ip is not None:
        sections.append(_ip(result.ip))
    if result.tls is not None:
        sections.append(_tls(result.tls))
    if result.http is not None:
        sections.append(_http(result.http))
    if result.subdomains is not None:
        sections.append(_subdomains(result.subdomains))
    sections.append(Section("Erros e consultas inconclusivas", tuple(Row("", error) for error in result.errors)))
    sections.append(
        Section("Fontes consultadas", tuple(Row(source.name, source.location) for source in result.sources))
    )
    sections.append(
        Section(
            "Consultas planejadas",
            tuple(
                Row(query.traffic.label, f"{query.module.label}: {query.description} (destino: {query.destination})")
                for query in result.plan
            ),
        )
    )
    return tuple(sections)


def _identification(result: ReconResult) -> Section:
    return Section(
        "Identificação",
        (
            Row("Alvo", f"{result.target.display} ({result.target.kind.label})"),
            Row("Valor normalizado", result.target.value),
            Row("Início da coleta", _timestamp(result.started_at)),
            Row("Fim da coleta", _timestamp(result.finished_at)),
            Row("Duração", f"{result.duration_seconds:.2f} s"),
            Row("Resolvedor DNS", result.resolver),
            Row("Situação geral", result.status.label),
            Row("Ferramenta", f"{result.tool_id} {result.tool_version}"),
            Row("Módulos executados", ", ".join(module.label for module in result.executed_modules) or EMPTY_LIST),
        ),
    )


def _modules(result: ReconResult) -> Section:
    rows = []
    for module in result.modules:
        detail = f"{module.status.label} em {module.duration_seconds:.2f} s"
        if module.note:
            detail += f"; {module.note}"
        rows.append(Row(module.module.label, detail))
    return Section("Módulos", tuple(rows))


def _domain(result: ReconResult) -> Section:
    intel = result.domain
    if intel is None:
        return Section("Domínio", ())
    return Section(
        "Domínio",
        (
            Row("Domínio", intel.domain),
            Row("Forma Unicode", intel.unicode_domain),
            Row("Domínio principal", intel.registrable_domain),
            Row("É subdomínio", "sim" if intel.is_subdomain else "não"),
            Row("IPv4", _join(intel.ipv4_addresses)),
            Row("IPv6", _join(intel.ipv6_addresses)),
            Row("CNAME", _join(intel.canonical_names)),
            Row("Servidores de nomes", _join(intel.name_servers)),
            Row("Servidores de e-mail (MX)", _join(intel.mail_exchangers)),
            Row("SPF", _join(intel.spf_records)),
            Row("DMARC", _join(intel.dmarc_records)),
            Row("SOA", intel.start_of_authority or NOT_AVAILABLE),
            Row("Subdomínios informados", _join(intel.user_subdomains)),
        ),
    )


def _dns(report: DnsReport) -> Section:
    rows = [Row("Resolvedor", report.resolver)]
    for answer in (*report.answers, *report.auxiliary_answers):
        if not answer.status.is_conclusive:
            rows.append(Row(f"{answer.rtype} {answer.name}", answer.status.label))
            continue
        records = answer.owned(answer.rtype) or answer.records
        if not records:
            rows.append(Row(f"{answer.rtype} {answer.name}", f"sem registros ({answer.status.label})"))
        for record in records:
            rows.append(Row(f"{record.rtype} {record.name}", f"{record.value} (TTL {record.ttl})"))
    return Section("Registros DNS", tuple(rows))


def _rdap(info: RdapDomainInfo) -> Section:
    return Section(
        "Registro do domínio (RDAP)",
        (
            Row("Consulta", info.query_name),
            Row("Registrador", info.registrar or NOT_AVAILABLE),
            Row("ID IANA do registrador", info.registrar_iana_id or NOT_AVAILABLE),
            Row("Registrado em", _date(info.registered_at)),
            Row("Expira em", _date(info.expires_at)),
            Row("Última alteração", _date(info.updated_at)),
            Row("Estados", _join(info.statuses)),
            Row("Servidores de nomes", _join(info.name_servers)),
            Row("Organização titular", info.registrant_organization or "não divulgada"),
            Row("DNSSEC", _boolean(info.delegation_signed)),
            Row("Fonte", info.source_url),
        ),
    )


def _ip(report: IpReport) -> Section:
    rows: list[Row] = []
    for info in report.addresses:
        prefix = info.address
        rows.append(Row(prefix, f"IPv{info.version}, {info.scope}"))
        rows.append(Row(f"{prefix} rede", info.network_name or NOT_AVAILABLE))
        rows.append(Row(f"{prefix} faixa", info.network_range or _join(info.cidrs)))
        rows.append(Row(f"{prefix} organização", info.organization or NOT_AVAILABLE))
        rows.append(Row(f"{prefix} país", info.country or NOT_AVAILABLE))
        if info.asn is not None:
            asn = info.asn
            rows.append(Row(f"{prefix} ASN", f"AS{asn.number} {asn.name} ({asn.prefix}, {asn.registry})".strip()))
        rows.extend(Row(f"{prefix} observação", note) for note in info.notes)
    if report.not_queried:
        rows.append(Row("Não consultados", _join(report.not_queried)))
    return Section("Endereços IP e ASN", tuple(rows))


def _tls(report: TlsReport) -> Section:
    rows = [
        Row("Destino", f"{report.host}:{report.port}"),
        Row("Endereço conectado", report.peer_address or NOT_AVAILABLE),
        Row("Validação", "aprovada" if report.verified else f"falhou: {report.verification_error}"),
        Row("Versão TLS", report.tls_version or NOT_AVAILABLE),
        Row("Cifra", report.cipher or NOT_AVAILABLE),
    ]
    if report.inspected_without_verification:
        rows.append(Row("Atenção", "certificado lido em um segundo handshake sem validação"))
    certificate = report.certificate
    if certificate is not None:
        rows.extend(
            (
                Row("Subject", certificate.subject),
                Row("Emissor", certificate.issuer),
                Row("SANs", _join(certificate.subject_alternative_names)),
                Row("Válido desde", _timestamp(certificate.not_before)),
                Row("Válido até", _timestamp(certificate.not_after)),
                Row("Dias restantes", str(report.days_remaining)),
                Row("Número de série", certificate.serial_number),
                Row("Assinatura", certificate.signature_algorithm),
                Row("SHA-256", certificate.sha256_fingerprint),
                Row("Autoassinado", "sim" if certificate.self_signed else "não"),
            )
        )
    return Section("Certificado e TLS", tuple(rows))


def _http(report: HttpReport) -> Section:
    rows = [
        Row("URLs consultadas", _join(report.requested_urls)),
        Row("URL final analisada", report.final_url),
        Row("Servidor declarado", report.server or NOT_AVAILABLE),
        Row("X-Powered-By", report.powered_by or NOT_AVAILABLE),
        Row("Tecnologias expostas", _join(report.technologies)),
        Row("Cabeçalhos de segurança presentes", _join(report.present_security_headers)),
        Row("Cabeçalhos de segurança ausentes", _join(report.missing_security_headers)),
        Row("HTTP redireciona para HTTPS", _boolean(report.plain_http_redirects_to_https)),
    ]
    for response in report.responses:
        rows.append(Row(f"{response.method} {response.url}", f"{response.status} {response.reason}".strip()))
        rows.extend(Row(f"  {name}", value) for name, value in response.headers)
    return Section("Cabeçalhos HTTP", tuple(rows))


def _subdomains(report: SubdomainReport) -> Section:
    rows = [Row("Domínio", report.domain), Row("Fontes", _join(report.sources_used))]
    for entry in report.entries:
        addresses = f": {_join(entry.addresses)}" if entry.addresses else ""
        rows.append(Row(entry.name, f"{entry.resolution.label}{addresses} (fonte: {_join(entry.sources)})"))
    if report.discarded_count:
        rows.append(Row("Descartados", f"{report.discarded_count}; exemplos: {_join(report.discarded_samples)}"))
    return Section("Subdomínios", tuple(rows))


def _timestamp(moment: datetime) -> str:
    return f"{moment:{TIMESTAMP_FORMAT}}"


def _date(moment: datetime | None) -> str:
    return f"{moment:{DATE_FORMAT}}" if moment is not None else NOT_AVAILABLE


def _boolean(value: bool | None) -> str:
    if value is None:
        return NOT_AVAILABLE
    return "sim" if value else "não"


def _join(values: tuple[str, ...]) -> str:
    return ", ".join(values) if values else EMPTY_LIST

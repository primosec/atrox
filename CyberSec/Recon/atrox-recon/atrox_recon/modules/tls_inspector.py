from __future__ import annotations

import ipaddress
import math
from dataclasses import replace
from datetime import datetime

from atrox_recon.application.context import RunContext
from atrox_recon.application.outcome import ModuleOutcome
from atrox_recon.application.ports import TlsProbe
from atrox_recon.domain.errors import TlsProtocolError
from atrox_recon.domain.findings import Finding, Severity
from atrox_recon.domain.intel import CertificateInfo, TlsHandshake, TlsReport
from atrox_recon.domain.modules import ModuleStatus, SourceRef

WEAK_PROTOCOLS = frozenset({"SSLv2", "SSLv3", "TLSv1", "TLSv1.1"})
WEAK_SIGNATURE_MARKERS = ("sha1", "md5")
SECONDS_PER_DAY = 86_400
DNS_PREFIX = "DNS:"
IP_PREFIX = "IP:"
WILDCARD = "*."
UNVERIFIED_NOTE = (
    "O certificado não foi lido porque a validação falhou; use --tls-inspect-invalid para inspecioná-lo sem validação"
)


def inspect_tls(
    context: RunContext,
    probe: TlsProbe,
    host: str,
    *,
    allow_unverified: bool,
) -> ModuleOutcome[TlsReport]:
    port = context.config.tls_port
    sources = (SourceRef("Handshake TLS direto com o alvo", f"{host}:{port}"),)
    context.consume_query()
    try:
        handshake = probe.handshake(host, port, verify=True, timeout=context.query_timeout())
    except TlsProtocolError as error:
        report = TlsReport(host=host, port=port, verified=False, verification_error=str(error))
        finding = Finding(Severity.HIGH, "tls.protocol", f"O servidor não negociou TLS 1.2 ou superior: {error}")
        return ModuleOutcome(report, ModuleStatus.OK, findings=(finding,), sources=sources)
    inspected_without_verification = False
    note = ""
    if not handshake.verified and allow_unverified:
        context.consume_query()
        unverified = probe.handshake(host, port, verify=False, timeout=context.query_timeout())
        handshake = replace(unverified, verified=False, verification_error=handshake.verification_error)
        inspected_without_verification = True
    elif not handshake.verified:
        note = UNVERIFIED_NOTE
    now = context.now()
    report = build_report(host, port, handshake, now, inspected_without_verification=inspected_without_verification)
    findings = tls_findings(report, now, expiring_days=context.config.expiring_certificate_days)
    return ModuleOutcome(report, ModuleStatus.OK, findings=findings, sources=sources, note=note)


def build_report(
    host: str,
    port: int,
    handshake: TlsHandshake,
    now: datetime,
    *,
    inspected_without_verification: bool,
) -> TlsReport:
    certificate = handshake.certificate
    days = None if certificate is None else days_until(certificate.not_after, now)
    return TlsReport(
        host=host,
        port=port,
        verified=handshake.verified,
        tls_version=handshake.tls_version,
        cipher=handshake.cipher,
        peer_address=handshake.peer_address,
        verification_error=handshake.verification_error,
        certificate=certificate,
        inspected_without_verification=inspected_without_verification,
        days_remaining=days,
    )


def days_until(moment: datetime, now: datetime) -> int:
    return math.floor((moment - now).total_seconds() / SECONDS_PER_DAY)


def tls_findings(report: TlsReport, now: datetime, *, expiring_days: int) -> tuple[Finding, ...]:
    findings: list[Finding] = []
    if not report.verified:
        reason = report.verification_error or "motivo não informado"
        findings.append(Finding(Severity.HIGH, "tls.unverified", f"O certificado não passou na validação: {reason}"))
    if report.tls_version in WEAK_PROTOCOLS:
        findings.append(Finding(Severity.HIGH, "tls.weak_protocol", f"Versão de TLS obsoleta: {report.tls_version}"))
    if report.certificate is not None:
        findings.extend(certificate_findings(report, report.certificate, now, expiring_days=expiring_days))
    return tuple(findings)


def certificate_findings(
    report: TlsReport,
    certificate: CertificateInfo,
    now: datetime,
    *,
    expiring_days: int,
) -> list[Finding]:
    findings: list[Finding] = []
    if certificate.not_before > now:
        findings.append(
            Finding(Severity.HIGH, "tls.not_yet_valid", f"Certificado válido só a partir de {certificate.not_before}")
        )
    days = days_until(certificate.not_after, now)
    if days < 0:
        findings.append(
            Finding(Severity.HIGH, "tls.expired", f"Certificado expirado em {certificate.not_after:%Y-%m-%d}")
        )
    elif days <= expiring_days:
        findings.append(Finding(Severity.MEDIUM, "tls.expiring", f"Certificado expira em {days} dia(s)"))
    if certificate.self_signed:
        findings.append(Finding(Severity.MEDIUM, "tls.self_signed", "Certificado autoassinado"))
    algorithm = certificate.signature_algorithm.lower()
    if any(marker in algorithm for marker in WEAK_SIGNATURE_MARKERS):
        findings.append(
            Finding(Severity.MEDIUM, "tls.weak_signature", f"Assinatura fraca: {certificate.signature_algorithm}")
        )
    if report.inspected_without_verification and not certificate_covers(report.host, certificate):
        findings.append(Finding(Severity.HIGH, "tls.name_mismatch", f"O certificado não cobre o nome {report.host}"))
    return findings


def certificate_covers(host: str, certificate: CertificateInfo) -> bool:
    wanted = host.lower()
    try:
        address = ipaddress.ip_address(wanted)
    except ValueError:
        address = None
    for name in certificate.subject_alternative_names:
        if address is not None and name.startswith(IP_PREFIX):
            if _same_address(name[len(IP_PREFIX) :], address):
                return True
        elif address is None and name.startswith(DNS_PREFIX) and _dns_matches(wanted, name[len(DNS_PREFIX) :]):
            return True
    if not certificate.subject_alternative_names and address is None:
        return _dns_matches(wanted, certificate.common_name)
    return False


def _same_address(text: str, address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    try:
        return ipaddress.ip_address(text) == address
    except ValueError:
        return False


def _dns_matches(host: str, pattern: str) -> bool:
    candidate = pattern.lower().rstrip(".")
    if candidate.startswith(WILDCARD):
        suffix = candidate[len(WILDCARD) :]
        head, _, rest = host.partition(".")
        return bool(head) and rest == suffix
    return host == candidate

from __future__ import annotations

from collections import Counter

from atrox_recon.domain.findings import Severity
from atrox_recon.domain.intel import SubdomainResolution
from atrox_recon.domain.modules import ModuleStatus
from atrox_recon.domain.result import ReconResult

DATE_FORMAT = "%Y-%m-%d"


def technical_summary(result: ReconResult) -> tuple[str, ...]:
    lines = [
        f"Alvo {result.target.display} ({result.target.kind.label}) analisado em {result.duration_seconds:.1f} s; "
        f"situação geral: {result.status.label}"
    ]
    lines.extend(_domain_lines(result))
    lines.extend(_registration_lines(result))
    lines.extend(_ip_lines(result))
    lines.extend(_tls_lines(result))
    lines.extend(_http_lines(result))
    lines.extend(_subdomain_lines(result))
    lines.append(_findings_line(result))
    failed = [module.module.label for module in result.modules if module.status is ModuleStatus.FAILED]
    if failed:
        lines.append(f"Módulos com falha: {', '.join(failed)}")
    return tuple(lines)


def _domain_lines(result: ReconResult) -> list[str]:
    intel = result.domain
    if intel is None:
        return []
    lines = [f"Domínio principal estimado: {intel.registrable_domain}"]
    if result.dns is not None:
        lines.append(
            f"DNS: {len(intel.ipv4_addresses)} IPv4, {len(intel.ipv6_addresses)} IPv6, "
            f"{len(intel.mail_exchangers)} MX, {len(intel.name_servers)} NS"
        )
    return lines


def _registration_lines(result: ReconResult) -> list[str]:
    info = result.rdap
    if info is None:
        return []
    registrar = info.registrar or "não informado"
    expires = f"{info.expires_at:{DATE_FORMAT}}" if info.expires_at else "não informada"
    return [f"Registro: registrador {registrar}; expiração {expires}"]


def _ip_lines(result: ReconResult) -> list[str]:
    if result.ip is None:
        return []
    lines: list[str] = []
    for info in result.ip.addresses:
        owner = info.organization or info.network_name or info.scope
        asn = f"AS{info.asn.number} {info.asn.name}".strip() if info.asn else "ASN não identificado"
        lines.append(f"IP {info.address}: {asn}; {owner}")
    return lines


def _tls_lines(result: ReconResult) -> list[str]:
    tls = result.tls
    if tls is None:
        return []
    state = "validado" if tls.verified else "não validado"
    line = f"TLS {tls.tls_version or 'versão desconhecida'}: certificado {state}"
    if tls.certificate is not None and tls.days_remaining is not None:
        line += f", expira em {tls.days_remaining} dia(s)"
    return [line]


def _http_lines(result: ReconResult) -> list[str]:
    http = result.http
    if http is None:
        return []
    server = http.server or "não declarado"
    return [f"HTTP: servidor {server}; {len(http.missing_security_headers)} cabeçalho(s) de segurança ausente(s)"]


def _subdomain_lines(result: ReconResult) -> list[str]:
    report = result.subdomains
    if report is None:
        return []
    resolved = sum(1 for entry in report.entries if entry.resolution is SubdomainResolution.RESOLVED)
    return [f"Subdomínios: {len(report.entries)} encontrado(s), {resolved} resolvido(s)"]


def _findings_line(result: ReconResult) -> str:
    counts = Counter(finding.severity for finding in result.findings)
    if not counts:
        return "Nenhum alerta gerado"
    parts = [f"{counts[severity]} {severity.label}" for severity in reversed(Severity) if counts[severity]]
    return f"Alertas: {', '.join(parts)}"

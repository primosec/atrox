from __future__ import annotations

import re
from dataclasses import dataclass

from atrox_recon.domain.findings import Finding, Severity
from atrox_recon.domain.intel import HttpResponseInfo

MIN_HSTS_SECONDS = 15_552_000
SECURITY_HEADERS: tuple[tuple[str, Severity, str], ...] = (
    ("strict-transport-security", Severity.MEDIUM, "HSTS ausente: o navegador aceita rebaixamento para HTTP"),
    ("content-security-policy", Severity.MEDIUM, "Content-Security-Policy ausente"),
    ("x-content-type-options", Severity.LOW, "X-Content-Type-Options ausente"),
    ("x-frame-options", Severity.LOW, "Proteção contra clickjacking ausente (X-Frame-Options ou frame-ancestors)"),
    ("referrer-policy", Severity.LOW, "Referrer-Policy ausente"),
    ("permissions-policy", Severity.INFO, "Permissions-Policy ausente"),
)
DISCLOSURE_HEADERS = (
    "x-powered-by",
    "x-aspnet-version",
    "x-aspnetmvc-version",
    "x-generator",
    "x-runtime",
    "x-drupal-cache",
)
TECHNOLOGY_HEADERS: dict[str, str] = {
    "cf-ray": "Cloudflare",
    "x-amz-cf-id": "Amazon CloudFront",
    "x-vercel-id": "Vercel",
    "x-nf-request-id": "Netlify",
    "x-github-request-id": "GitHub Pages",
    "x-azure-ref": "Azure Front Door",
    "x-drupal-cache": "Drupal",
    "x-shopify-stage": "Shopify",
    "x-wix-request-id": "Wix",
    "x-akamai-transformed": "Akamai",
}
TECHNOLOGY_COOKIES: dict[str, str] = {
    "phpsessid": "PHP",
    "jsessionid": "Java (Servlet)",
    "asp.net_sessionid": "ASP.NET",
    "laravel_session": "Laravel",
    "ci_session": "CodeIgniter",
    "connect.sid": "Node.js (Express)",
    "wordpress_": "WordPress",
    "wp-settings-": "WordPress",
    "_shopify": "Shopify",
    "django": "Django",
}
UNSAFE_CSP_TOKENS = ("'unsafe-inline'", "'unsafe-eval'")
_VERSION_PATTERN = re.compile(r"\d+(?:\.\d+)+")
_MAX_AGE_PATTERN = re.compile(r"max-age\s*=\s*\"?(\d+)", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class HeaderAnalysis:
    findings: tuple[Finding, ...]
    present: tuple[str, ...]
    missing: tuple[str, ...]
    technologies: tuple[str, ...]
    server: str
    powered_by: str


def analyze_headers(response: HttpResponseInfo, *, https: bool) -> HeaderAnalysis:
    findings: list[Finding] = []
    present: list[str] = []
    missing: list[str] = []
    for name, severity, message in SECURITY_HEADERS:
        if name == "strict-transport-security" and not https:
            continue
        if _has_protection(response, name):
            present.append(name)
        else:
            missing.append(name)
            findings.append(Finding(severity, f"http.missing.{name}", message))
    findings.extend(_policy_findings(response, https=https))
    findings.extend(_disclosure_findings(response))
    findings.extend(_cookie_findings(response, https=https))
    findings.extend(_cors_findings(response))
    return HeaderAnalysis(
        findings=tuple(findings),
        present=tuple(present),
        missing=tuple(missing),
        technologies=detect_technologies(response),
        server=response.header("server") or "",
        powered_by=response.header("x-powered-by") or "",
    )


def detect_technologies(response: HttpResponseInfo) -> tuple[str, ...]:
    found: list[str] = []
    for header in ("server", "x-powered-by", "x-generator"):
        value = response.header(header)
        if value:
            found.append(value)
    found.extend(label for header, label in TECHNOLOGY_HEADERS.items() if response.header(header) is not None)
    for cookie in response.header_values("set-cookie"):
        name = cookie.split("=", 1)[0].strip().lower()
        found.extend(label for prefix, label in TECHNOLOGY_COOKIES.items() if name.startswith(prefix))
    unique: dict[str, str] = {}
    for technology in found:
        unique.setdefault(technology.lower(), technology)
    return tuple(unique.values())


def _has_protection(response: HttpResponseInfo, name: str) -> bool:
    if response.header(name) is not None:
        return True
    if name == "x-frame-options":
        policy = (response.header("content-security-policy") or "").lower()
        return "frame-ancestors" in policy
    return False


def _policy_findings(response: HttpResponseInfo, *, https: bool) -> list[Finding]:
    findings: list[Finding] = []
    hsts = response.header("strict-transport-security")
    if https and hsts is not None:
        match = _MAX_AGE_PATTERN.search(hsts)
        if match is None or int(match.group(1)) < MIN_HSTS_SECONDS:
            findings.append(Finding(Severity.LOW, "http.hsts_short", "HSTS com max-age inferior a 180 dias"))
    policy = (response.header("content-security-policy") or "").lower()
    if any(token in policy for token in UNSAFE_CSP_TOKENS):
        findings.append(
            Finding(Severity.LOW, "http.csp_unsafe", "Content-Security-Policy permite 'unsafe-inline' ou 'unsafe-eval'")
        )
    options = response.header("x-content-type-options")
    if options is not None and options.strip().lower() != "nosniff":
        findings.append(Finding(Severity.LOW, "http.nosniff", "X-Content-Type-Options diferente de nosniff"))
    return findings


def _disclosure_findings(response: HttpResponseInfo) -> list[Finding]:
    findings: list[Finding] = []
    server = response.header("server")
    if server and _VERSION_PATTERN.search(server):
        findings.append(Finding(Severity.LOW, "http.server_version", f"O cabeçalho Server expõe versão: {server}"))
    for header in DISCLOSURE_HEADERS:
        value = response.header(header)
        if value:
            findings.append(
                Finding(Severity.LOW, f"http.disclosure.{header}", f"Cabeçalho {header} expõe tecnologia: {value}")
            )
    return findings


def _cookie_findings(response: HttpResponseInfo, *, https: bool) -> list[Finding]:
    findings: list[Finding] = []
    for cookie in response.header_values("set-cookie"):
        name = cookie.split("=", 1)[0].strip()
        attributes = {part.strip().split("=", 1)[0].lower() for part in cookie.split(";")[1:]}
        missing = [
            label
            for label, attribute, required in (
                ("Secure", "secure", https),
                ("HttpOnly", "httponly", True),
                ("SameSite", "samesite", True),
            )
            if required and attribute not in attributes
        ]
        if missing:
            severity = Severity.MEDIUM if "Secure" in missing else Severity.LOW
            findings.append(
                Finding(severity, "http.cookie_flags", f"Cookie {name} sem os atributos: {', '.join(missing)}")
            )
    return findings


def _cors_findings(response: HttpResponseInfo) -> list[Finding]:
    origin = (response.header("access-control-allow-origin") or "").strip()
    credentials = (response.header("access-control-allow-credentials") or "").strip().lower()
    if origin == "*" and credentials == "true":
        return [Finding(Severity.HIGH, "http.cors_wildcard", "CORS com origem * e credenciais habilitadas")]
    if origin.lower() == "null":
        return [Finding(Severity.MEDIUM, "http.cors_null", "CORS aceita a origem null")]
    return []

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

from atrox_recon.application.context import RunContext
from atrox_recon.application.outcome import ModuleOutcome
from atrox_recon.application.ports import HttpProbe
from atrox_recon.domain.errors import NetworkError, QueryLimitExceededError
from atrox_recon.domain.findings import Finding, Severity
from atrox_recon.domain.intel import HttpReport, HttpResponseInfo
from atrox_recon.domain.modules import ModuleStatus, SourceRef
from atrox_recon.domain.target import Target, estimate_registrable_domain, is_within_domain
from atrox_recon.domain.text import printable
from atrox_recon.modules.header_analysis import analyze_headers

REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
WEB_SCHEMES = ("https", "http")
LOCATION_EXCERPT = 120


@dataclass(frozen=True, slots=True)
class RedirectChain:
    requested_url: str
    responses: tuple[HttpResponseInfo, ...]
    error: str = ""
    note: str = ""

    @property
    def final(self) -> HttpResponseInfo | None:
        return self.responses[-1] if self.responses else None


def collect_headers(context: RunContext, probe: HttpProbe, target: Target) -> ModuleOutcome[HttpReport]:
    chains = {
        scheme: follow_redirects(context, probe, target, f"{scheme}://{target.url_host}/") for scheme in WEB_SCHEMES
    }
    secure, plain = chains["https"], chains["http"]
    errors = tuple(f"{chain.requested_url}: {chain.error}" for chain in (secure, plain) if chain.error)
    notes = " ".join(chain.note for chain in (secure, plain) if chain.note)
    sources = tuple(SourceRef("Requisição HTTP direta ao alvo", chain.requested_url) for chain in (secure, plain))
    reference = secure.final or plain.final
    if reference is None:
        return ModuleOutcome(None, ModuleStatus.FAILED, errors=errors, sources=sources, note=notes)
    analysis = analyze_headers(reference, https=urlsplit(reference.url).scheme == "https")
    redirects_to_https = _redirects_to_https(plain)
    findings = list(analysis.findings)
    if secure.final is None and plain.final is not None:
        findings.append(Finding(Severity.MEDIUM, "http.no_https", "O site responde apenas em HTTP, sem TLS"))
    elif redirects_to_https is False:
        findings.append(Finding(Severity.MEDIUM, "http.no_redirect", "HTTP não redireciona para HTTPS"))
    report = HttpReport(
        requested_urls=(secure.requested_url, plain.requested_url),
        final_url=reference.url,
        responses=(*secure.responses, *plain.responses),
        server=analysis.server,
        powered_by=analysis.powered_by,
        technologies=analysis.technologies,
        present_security_headers=analysis.present,
        missing_security_headers=analysis.missing,
        plain_http_redirects_to_https=redirects_to_https,
    )
    status = ModuleStatus.PARTIAL if errors else ModuleStatus.OK
    return ModuleOutcome(report, status, findings=tuple(findings), errors=errors, sources=sources, note=notes)


def follow_redirects(context: RunContext, probe: HttpProbe, target: Target, url: str) -> RedirectChain:
    responses: list[HttpResponseInfo] = []
    current = url
    for _ in range(context.config.max_redirects + 1):
        try:
            context.consume_query()
            context.logger.debug("Requisição HTTP %s", current)
            response = probe.fetch_headers(current, timeout=context.query_timeout())
        except (NetworkError, QueryLimitExceededError) as error:
            return RedirectChain(url, tuple(responses), error=str(error))
        responses.append(response)
        location = response.header("location")
        if response.status not in REDIRECT_STATUSES or not location:
            return RedirectChain(url, tuple(responses))
        following = _joined(current, location)
        if following is None:
            note = f"Redirecionamento com destino inválido não seguido: {printable(location, LOCATION_EXCERPT)}."
            return RedirectChain(url, tuple(responses), note=note)
        if not in_scope(following, target):
            note = f"Redirecionamento para fora do escopo não seguido: {printable(following, LOCATION_EXCERPT)}."
            return RedirectChain(url, tuple(responses), note=note)
        current = following
    return RedirectChain(url, tuple(responses), note=f"Limite de {context.config.max_redirects} redirecionamentos.")


def _joined(base: str, location: str) -> str | None:
    try:
        joined = urljoin(base, location)
        urlsplit(joined)
    except ValueError:
        return None
    return joined


def in_scope(url: str, target: Target) -> bool:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if parts.scheme not in WEB_SCHEMES or not host:
        return False
    if target.is_ip:
        return host == target.value
    return is_within_domain(host, estimate_registrable_domain(target.value))


def _redirects_to_https(chain: RedirectChain) -> bool | None:
    if not chain.responses:
        return None
    return any(urlsplit(response.url).scheme == "https" for response in chain.responses)

from __future__ import annotations

from tech_fingerprint.application.options import FingerprintOptions
from tech_fingerprint.domain.result import PlannedRequest
from tech_fingerprint.domain.target import WebTarget


def build_plan(target: WebTarget, options: FingerprintOptions) -> tuple[PlannedRequest, ...]:
    details = [f"página informada, corpo lido até {options.max_kib} KiB"]
    if target.uses_tls:
        details.append("certificado TLS validado" if options.verify_tls else "certificado TLS NÃO validado")
    plan = [PlannedRequest("GET", target.url, "; ".join(details))]
    if options.max_redirects:
        plan.append(
            PlannedRequest(
                "GET",
                f"mesmo site ({target.site})",
                f"até {options.max_redirects} redirecionamento(s); destinos fora do site não são seguidos",
            )
        )
    return tuple(plan)

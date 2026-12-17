from __future__ import annotations

from dataclasses import dataclass, fields

from atrox_recon.domain.errors import ConfigurationError

_LIMITS: dict[str, tuple[float, float]] = {
    "query_timeout": (0.5, 60),
    "passive_source_timeout": (1, 120),
    "budget_seconds": (5, 3_600),
    "max_workers": (1, 32),
    "max_total_queries": (1, 5_000),
    "max_auxiliary_hosts": (0, 50),
    "max_ip_lookups": (0, 16),
    "max_user_subdomains": (0, 500),
    "max_subdomains": (0, 5_000),
    "max_resolved_subdomains": (0, 1_000),
    "max_json_bytes": (1_024, 20_000_000),
    "max_passive_bytes": (1_024, 50_000_000),
    "max_http_body_bytes": (0, 1_048_576),
    "max_redirects": (0, 10),
    "tls_port": (1, 65_535),
    "expiring_certificate_days": (1, 365),
    "expiring_domain_days": (1, 365),
    "recent_registration_days": (1, 365),
    "dns_retries": (0, 3),
}


@dataclass(frozen=True, slots=True)
class ReconConfig:
    query_timeout: float = 8.0
    passive_source_timeout: float = 30.0
    budget_seconds: float = 240.0
    max_workers: int = 6
    max_total_queries: int = 400
    max_auxiliary_hosts: int = 10
    max_ip_lookups: int = 4
    max_user_subdomains: int = 50
    max_subdomains: int = 200
    max_resolved_subdomains: int = 100
    max_json_bytes: int = 2_000_000
    max_passive_bytes: int = 10_000_000
    max_http_body_bytes: int = 65_536
    max_redirects: int = 3
    tls_port: int = 443
    expiring_certificate_days: int = 30
    expiring_domain_days: int = 30
    recent_registration_days: int = 30
    dns_retries: int = 1

    def __post_init__(self) -> None:
        for field in fields(self):
            minimum, maximum = _LIMITS[field.name]
            value = getattr(self, field.name)
            if isinstance(value, bool) or not minimum <= value <= maximum:
                raise ConfigurationError(
                    f"Configuração {field.name} fora do intervalo permitido ({minimum} a {maximum})"
                )

from __future__ import annotations

from dataclasses import dataclass

from atrox_recon.config.settings import ReconConfig
from atrox_recon.domain.errors import ConfigurationError
from atrox_recon.domain.target import Target


@dataclass(frozen=True, slots=True)
class ReconOptions:
    dns: bool = True
    rdap: bool = True
    ip: bool = True
    subdomains: tuple[str, ...] = ()
    passive_sources: bool = False
    tls: bool = False
    tls_inspect_invalid: bool = False
    http: bool = False

    @property
    def collects_subdomains(self) -> bool:
        return bool(self.subdomains) or self.passive_sources

    @property
    def active_modules(self) -> tuple[str, ...]:
        return tuple(name for name, enabled in (("TLS", self.tls), ("HTTP", self.http)) if enabled)

    def validate_for(self, target: Target, config: ReconConfig) -> None:
        if self.tls_inspect_invalid and not self.tls:
            raise ConfigurationError("A inspeção sem validação (--tls-inspect-invalid) exige a inspeção TLS (--tls)")
        if target.is_ip and self.collects_subdomains:
            raise ConfigurationError("A coleta de subdomínios só se aplica a alvos de domínio")
        if len(self.subdomains) > config.max_user_subdomains:
            raise ConfigurationError(f"Informe no máximo {config.max_user_subdomains} subdomínios por análise")

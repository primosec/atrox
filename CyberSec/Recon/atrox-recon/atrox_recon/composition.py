from __future__ import annotations

import logging

from atrox_recon import USER_AGENT
from atrox_recon.application.service import ReconService
from atrox_recon.config.settings import ReconConfig
from atrox_recon.domain.errors import ConfigurationError
from atrox_recon.infrastructure.clock import SystemClock
from atrox_recon.infrastructure.ct_source import CrtShSource
from atrox_recon.infrastructure.dns_client import SocketDnsResolver
from atrox_recon.infrastructure.http_probe import HttpHeaderProbe
from atrox_recon.infrastructure.json_fetcher import HttpsJsonFetcher
from atrox_recon.infrastructure.rdap_directory import IanaRdapDirectory
from atrox_recon.infrastructure.resolv_conf import read_system_resolver
from atrox_recon.infrastructure.tls_probe import SocketTlsProbe


def create_recon_service(
    config: ReconConfig | None = None,
    resolver_address: str | None = None,
    logger: logging.Logger | None = None,
) -> ReconService:
    chosen = config or ReconConfig()
    address = resolver_address or read_system_resolver()
    if address is None:
        raise ConfigurationError("Nenhum resolvedor DNS encontrado em /etc/resolv.conf; informe um com --resolver")
    fetcher = HttpsJsonFetcher(user_agent=USER_AGENT, max_redirects=chosen.max_redirects)
    return ReconService(
        config=chosen,
        resolver=SocketDnsResolver(address, retries=chosen.dns_retries),
        rdap_directory=IanaRdapDirectory(fetcher),
        json_fetcher=fetcher,
        passive_sources=(CrtShSource(fetcher),),
        tls_probe=SocketTlsProbe(),
        http_probe=HttpHeaderProbe(user_agent=USER_AGENT, max_body_bytes=chosen.max_http_body_bytes),
        clock=SystemClock(),
        logger=logger,
    )

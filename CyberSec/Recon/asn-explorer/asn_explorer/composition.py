from __future__ import annotations

from asn_explorer import SOURCE_APP, USER_AGENT
from asn_explorer.application.service import ExplorerService
from asn_explorer.infrastructure.clock import SystemClock
from asn_explorer.infrastructure.https_json import HttpsJsonFetcher
from asn_explorer.infrastructure.rdap import TRUSTED_REGISTRY_DOMAINS, IanaRdapRegistry
from asn_explorer.infrastructure.ripestat import RipestatRouting


def create_explorer_service() -> ExplorerService:
    fetcher = HttpsJsonFetcher(user_agent=USER_AGENT, trusted_domains=TRUSTED_REGISTRY_DOMAINS)
    return ExplorerService(
        IanaRdapRegistry(fetcher),
        RipestatRouting(fetcher, source_app=SOURCE_APP),
        SystemClock(),
    )

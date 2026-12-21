from __future__ import annotations

from pathlib import Path

from url_collector import USER_AGENT
from url_collector.application.service import CollectorService
from url_collector.infrastructure.clock import SystemClock
from url_collector.infrastructure.export_file import PrivateExportWriter
from url_collector.infrastructure.https_text import HttpsTextFetcher
from url_collector.infrastructure.local_file import LocalTextFileReader
from url_collector.infrastructure.wayback import TRUSTED_DOMAINS, WaybackArchive

TOOL_ROOT = Path(__file__).resolve().parent.parent


def create_collector_service() -> CollectorService:
    fetcher = HttpsTextFetcher(user_agent=USER_AGENT, trusted_domains=TRUSTED_DOMAINS)
    return CollectorService(
        LocalTextFileReader(), WaybackArchive(fetcher), PrivateExportWriter(TOOL_ROOT), SystemClock()
    )

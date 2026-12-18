from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class RegistryRecord:
    asn: int
    rdap_url: str
    registry: str
    handle: str = ""
    name: str = ""
    first_asn: int | None = None
    last_asn: int | None = None
    country: str = ""
    allocation: str = ""
    statuses: tuple[str, ...] = ()
    registered_at: datetime | None = None
    last_changed_at: datetime | None = None
    organization: str = ""
    description: str = ""
    abuse_emails: tuple[str, ...] = ()
    whois_server: str = ""

    @property
    def covers_range(self) -> bool:
        return (
            self.first_asn is not None
            and self.last_asn is not None
            and (self.first_asn, self.last_asn) != (self.asn, self.asn)
        )

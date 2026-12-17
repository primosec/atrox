from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from atrox_recon.domain.dns import DnsAnswer, RecordType


@dataclass(frozen=True, slots=True)
class DomainIntel:
    domain: str
    unicode_domain: str
    registrable_domain: str
    is_subdomain: bool
    ipv4_addresses: tuple[str, ...] = ()
    ipv6_addresses: tuple[str, ...] = ()
    canonical_names: tuple[str, ...] = ()
    name_servers: tuple[str, ...] = ()
    mail_exchangers: tuple[str, ...] = ()
    txt_records: tuple[str, ...] = ()
    spf_records: tuple[str, ...] = ()
    dmarc_records: tuple[str, ...] = ()
    start_of_authority: str = ""
    user_subdomains: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class DnsReport:
    resolver: str
    answers: tuple[DnsAnswer, ...] = ()
    auxiliary_answers: tuple[DnsAnswer, ...] = ()

    def answer(self, name: str, rtype: RecordType) -> DnsAnswer | None:
        for answer in (*self.answers, *self.auxiliary_answers):
            if answer.name == name and answer.rtype is rtype:
                return answer
        return None

    def values(self, name: str, rtype: RecordType) -> tuple[str, ...]:
        answer = self.answer(name, rtype)
        return answer.values() if answer is not None else ()

    def addresses(self, name: str, rtype: RecordType) -> tuple[str, ...]:
        answer = self.answer(name, rtype)
        return answer.addresses if answer is not None else ()


@dataclass(frozen=True, slots=True)
class RdapDomainInfo:
    query_name: str
    source_url: str
    handle: str = ""
    ldh_name: str = ""
    registrar: str = ""
    registrar_iana_id: str = ""
    registered_at: datetime | None = None
    expires_at: datetime | None = None
    updated_at: datetime | None = None
    statuses: tuple[str, ...] = ()
    name_servers: tuple[str, ...] = ()
    registrant_organization: str = ""
    registrant_disclosed: bool = False
    delegation_signed: bool | None = None


@dataclass(frozen=True, slots=True)
class AsnInfo:
    number: int
    prefix: str = ""
    country: str = ""
    registry: str = ""
    name: str = ""


@dataclass(frozen=True, slots=True)
class IpInfo:
    address: str
    version: int
    scope: str
    is_global: bool
    network_name: str = ""
    network_handle: str = ""
    network_range: str = ""
    cidrs: tuple[str, ...] = ()
    country: str = ""
    organization: str = ""
    rdap_url: str = ""
    asn: AsnInfo | None = None
    notes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class IpReport:
    addresses: tuple[IpInfo, ...] = ()
    not_queried: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class CertificateInfo:
    subject: str
    issuer: str
    common_name: str
    subject_alternative_names: tuple[str, ...]
    not_before: datetime
    not_after: datetime
    serial_number: str
    signature_algorithm: str
    sha256_fingerprint: str
    self_signed: bool


@dataclass(frozen=True, slots=True)
class TlsHandshake:
    verified: bool
    tls_version: str = ""
    cipher: str = ""
    peer_address: str = ""
    verification_error: str = ""
    certificate: CertificateInfo | None = None


@dataclass(frozen=True, slots=True)
class TlsReport:
    host: str
    port: int
    verified: bool
    tls_version: str = ""
    cipher: str = ""
    peer_address: str = ""
    verification_error: str = ""
    certificate: CertificateInfo | None = None
    inspected_without_verification: bool = False
    days_remaining: int | None = None


@dataclass(frozen=True, slots=True)
class HttpResponseInfo:
    url: str
    method: str
    status: int
    reason: str
    headers: tuple[tuple[str, str], ...] = ()

    def header(self, name: str) -> str | None:
        values = self.header_values(name)
        return values[0] if values else None

    def header_values(self, name: str) -> tuple[str, ...]:
        wanted = name.lower()
        return tuple(value for key, value in self.headers if key == wanted)


@dataclass(frozen=True, slots=True)
class HttpReport:
    requested_urls: tuple[str, ...]
    final_url: str
    responses: tuple[HttpResponseInfo, ...]
    server: str = ""
    powered_by: str = ""
    technologies: tuple[str, ...] = ()
    present_security_headers: tuple[str, ...] = ()
    missing_security_headers: tuple[str, ...] = ()
    plain_http_redirects_to_https: bool | None = None


class SubdomainResolution(StrEnum):
    RESOLVED = "resolved"
    NO_ADDRESS = "no_address"
    NOT_FOUND = "not_found"
    INCONCLUSIVE = "inconclusive"
    NOT_CHECKED = "not_checked"

    @property
    def label(self) -> str:
        return _RESOLUTION_LABELS[self]


_RESOLUTION_LABELS: dict[SubdomainResolution, str] = {
    SubdomainResolution.RESOLVED: "resolvido",
    SubdomainResolution.NO_ADDRESS: "sem endereço",
    SubdomainResolution.NOT_FOUND: "inexistente (NXDOMAIN)",
    SubdomainResolution.INCONCLUSIVE: "inconclusivo",
    SubdomainResolution.NOT_CHECKED: "não verificado (limite de consultas)",
}


@dataclass(frozen=True, slots=True)
class SubdomainEntry:
    name: str
    sources: tuple[str, ...]
    resolution: SubdomainResolution
    addresses: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SubdomainReport:
    domain: str
    entries: tuple[SubdomainEntry, ...] = ()
    sources_used: tuple[str, ...] = ()
    discarded_count: int = 0
    discarded_samples: tuple[str, ...] = ()
    truncated: bool = False

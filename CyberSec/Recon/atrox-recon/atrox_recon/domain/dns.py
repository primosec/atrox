from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class RecordType(StrEnum):
    A = "A"
    NS = "NS"
    CNAME = "CNAME"
    SOA = "SOA"
    MX = "MX"
    TXT = "TXT"
    AAAA = "AAAA"

    @property
    def code(self) -> int:
        return _RECORD_CODES[self]

    @classmethod
    def from_code(cls, code: int) -> RecordType | None:
        return _RECORD_TYPES_BY_CODE.get(code)


_RECORD_CODES: dict[RecordType, int] = {
    RecordType.A: 1,
    RecordType.NS: 2,
    RecordType.CNAME: 5,
    RecordType.SOA: 6,
    RecordType.MX: 15,
    RecordType.TXT: 16,
    RecordType.AAAA: 28,
}
_RECORD_TYPES_BY_CODE: dict[int, RecordType] = {code: rtype for rtype, code in _RECORD_CODES.items()}
ADDRESS_RECORD_TYPES = (RecordType.A, RecordType.AAAA)


class DnsStatus(StrEnum):
    NOERROR = "NOERROR"
    NXDOMAIN = "NXDOMAIN"
    SERVFAIL = "SERVFAIL"
    REFUSED = "REFUSED"
    OTHER = "OTHER"
    TIMEOUT = "TIMEOUT"
    ERROR = "ERROR"

    @property
    def label(self) -> str:
        return _STATUS_LABELS[self]

    @property
    def is_conclusive(self) -> bool:
        return self in {DnsStatus.NOERROR, DnsStatus.NXDOMAIN}


_STATUS_LABELS: dict[DnsStatus, str] = {
    DnsStatus.NOERROR: "resposta válida",
    DnsStatus.NXDOMAIN: "nome inexistente (NXDOMAIN)",
    DnsStatus.SERVFAIL: "falha no servidor (SERVFAIL)",
    DnsStatus.REFUSED: "consulta recusada (REFUSED)",
    DnsStatus.OTHER: "código de resposta inesperado",
    DnsStatus.TIMEOUT: "sem resposta (tempo esgotado)",
    DnsStatus.ERROR: "erro de comunicação",
}


@dataclass(frozen=True, slots=True)
class DnsRecord:
    name: str
    rtype: RecordType
    ttl: int
    value: str


@dataclass(frozen=True, slots=True)
class DnsResponse:
    status: DnsStatus
    records: tuple[DnsRecord, ...] = ()


@dataclass(frozen=True, slots=True)
class DnsAnswer:
    name: str
    rtype: RecordType
    status: DnsStatus
    server: str
    records: tuple[DnsRecord, ...] = ()
    error: str = ""

    def owned(self, rtype: RecordType | None = None) -> tuple[DnsRecord, ...]:
        return tuple(
            record for record in self.records if record.name == self.name and (rtype is None or record.rtype is rtype)
        )

    def values(self) -> tuple[str, ...]:
        return tuple(record.value for record in self.owned(self.rtype))

    @property
    def addresses(self) -> tuple[str, ...]:
        return tuple(record.value for record in self.records if record.rtype in ADDRESS_RECORD_TYPES)

    @property
    def describe_failure(self) -> str:
        detail = f" ({self.error})" if self.error else ""
        return f"{self.rtype} {self.name}: {self.status.label}{detail}"

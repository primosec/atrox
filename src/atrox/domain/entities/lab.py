from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime

from atrox.domain.errors import DomainValidationError
from atrox.domain.value_objects import (
    FindingSeverity,
    LabPurpose,
    MachineState,
    NetworkAttachmentKind,
    validate_connection_uri,
)

_DOMAIN_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


@dataclass(frozen=True, slots=True)
class LabEnvironment:
    name: str
    purpose: LabPurpose
    domain_name: str
    connection_uri: str = "qemu:///system"
    clean_snapshot: str = ""
    notes: str = ""
    created_at: datetime | None = None
    id: int | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise DomainValidationError("O nome do laboratório é obrigatório")
        if not _DOMAIN_NAME_PATTERN.fullmatch(self.domain_name):
            raise DomainValidationError(f"Nome de VM inválido: {self.domain_name!r}")
        validate_connection_uri(self.connection_uri)


@dataclass(frozen=True, slots=True)
class NetworkAttachment:
    kind: NetworkAttachmentKind
    source: str = ""


@dataclass(frozen=True, slots=True)
class MachineConfiguration:
    name: str
    state: MachineState
    network_attachments: tuple[NetworkAttachment, ...] = ()
    shared_folders: tuple[str, ...] = ()
    clipboard_sharing: bool | None = None
    usb_redirection: bool | None = None


@dataclass(frozen=True, slots=True)
class VirtualMachine:
    name: str
    state: MachineState
    uuid: str = ""


@dataclass(frozen=True, slots=True)
class Snapshot:
    name: str
    created_at: datetime | None = None
    is_current: bool = False


@dataclass(frozen=True, slots=True)
class VirtualNetwork:
    name: str
    forward_mode: NetworkAttachmentKind
    active: bool
    bridge: str = ""


@dataclass(frozen=True, slots=True)
class IsolationFinding:
    severity: FindingSeverity
    message: str


@dataclass(frozen=True, slots=True)
class IsolationAssessment:
    machine: MachineConfiguration
    purpose: LabPurpose
    findings: tuple[IsolationFinding, ...] = field(default_factory=tuple)

    @property
    def is_acceptable(self) -> bool:
        return all(finding.severity is not FindingSeverity.CRITICAL for finding in self.findings)

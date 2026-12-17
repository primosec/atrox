from __future__ import annotations

from enum import StrEnum


class LabPurpose(StrEnum):
    GENERAL = "general"
    PENTEST = "pentest"
    MALWARE_ANALYSIS = "malware_analysis"


class MachineState(StrEnum):
    RUNNING = "running"
    PAUSED = "paused"
    SHUT_OFF = "shut_off"
    CRASHED = "crashed"
    UNKNOWN = "unknown"


class NetworkAttachmentKind(StrEnum):
    NONE = "none"
    ISOLATED = "isolated"
    NAT = "nat"
    BRIDGE = "bridge"
    USER = "user"
    DIRECT = "direct"
    UNKNOWN = "unknown"


class FindingSeverity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class DatabaseEncryption(StrEnum):
    SQLCIPHER = "sqlcipher"
    NONE = "none"

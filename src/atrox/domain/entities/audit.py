from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType

from atrox.domain.value_objects import AuditEventType


@dataclass(frozen=True, slots=True)
class AuditEvent:
    event_type: AuditEventType
    occurred_at: datetime
    message: str
    details: Mapping[str, str] = field(default_factory=lambda: MappingProxyType({}))
    id: int | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "details", MappingProxyType(dict(self.details)))

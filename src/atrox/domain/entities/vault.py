from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime

from atrox.domain.errors import DomainValidationError
from atrox.domain.value_objects import DatabaseEncryption

VAULT_FORMAT_VERSION = 1
MIN_SALT_BYTES = 16


@dataclass(frozen=True, slots=True)
class KdfParameters:
    time_cost: int = 3
    memory_cost_kib: int = 65_536
    parallelism: int = 4
    key_length: int = 32
    version: int = 1

    def __post_init__(self) -> None:
        if self.time_cost < 1 or self.memory_cost_kib < 8 * self.parallelism or self.parallelism < 1:
            raise DomainValidationError("Parâmetros de derivação de chave inválidos")
        if self.key_length != 32:
            raise DomainValidationError("Tamanho de chave não suportado")


@dataclass(frozen=True, slots=True)
class LockoutState:
    failed_attempts: int = 0
    locked_until: datetime | None = None


@dataclass(frozen=True, slots=True)
class VaultHeader:
    password_hash: str
    key_salt: bytes
    kdf: KdfParameters
    encryption: DatabaseEncryption
    created_at: datetime
    updated_at: datetime
    lockout: LockoutState = field(default_factory=LockoutState)
    format_version: int = VAULT_FORMAT_VERSION

    def __post_init__(self) -> None:
        if len(self.key_salt) < MIN_SALT_BYTES:
            raise DomainValidationError("Salt de derivação de chave muito curto")

    def with_lockout(self, lockout: LockoutState, now: datetime) -> VaultHeader:
        return replace(self, lockout=lockout, updated_at=now)

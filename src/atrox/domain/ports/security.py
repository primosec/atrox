from __future__ import annotations

from typing import Protocol

from atrox.domain.entities import KdfParameters, VaultHeader


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...

    def verify(self, password_hash: str, password: str) -> bool: ...

    def needs_rehash(self, password_hash: str) -> bool: ...


class KeyDeriver(Protocol):
    def derive(self, password: str, salt: bytes, parameters: KdfParameters) -> bytearray: ...


class SecureRandom(Protocol):
    def token_bytes(self, length: int) -> bytes: ...


class VaultStore(Protocol):
    def exists(self) -> bool: ...

    def load(self) -> VaultHeader: ...

    def save(self, header: VaultHeader) -> None: ...

from __future__ import annotations

import hashlib
import hmac

from atrox.domain.entities import KdfParameters, VaultHeader
from atrox.domain.errors import VaultNotInitializedError

FAKE_HASH_PREFIX = "fake$"


class FakePasswordHasher:
    def __init__(self) -> None:
        self.rehash_required = False
        self.hash_calls = 0
        self.verify_calls = 0

    def hash(self, password: str) -> str:
        self.hash_calls += 1
        return FAKE_HASH_PREFIX + password

    def verify(self, password_hash: str, password: str) -> bool:
        self.verify_calls += 1
        return hmac.compare_digest(password_hash, FAKE_HASH_PREFIX + password)

    def needs_rehash(self, password_hash: str) -> bool:
        return self.rehash_required


class FakeKeyDeriver:
    def __init__(self) -> None:
        self.issued: list[bytearray] = []
        self.salts: list[bytes] = []
        self.parameters: list[KdfParameters] = []

    def derive(self, password: str, salt: bytes, parameters: KdfParameters) -> bytearray:
        digest = hashlib.blake2b(password.encode("utf-8"), salt=salt[:16], digest_size=parameters.key_length)
        key = bytearray(digest.digest())
        self.issued.append(key)
        self.salts.append(salt)
        self.parameters.append(parameters)
        return key

    @staticmethod
    def expected_key(password: str, salt: bytes, parameters: KdfParameters | None = None) -> bytes:
        length = (parameters or KdfParameters()).key_length
        return hashlib.blake2b(password.encode("utf-8"), salt=salt[:16], digest_size=length).digest()

    @property
    def all_issued_wiped(self) -> bool:
        return all(not any(key) for key in self.issued)


class FakeSecureRandom:
    def __init__(self) -> None:
        self._calls = 0

    def token_bytes(self, length: int) -> bytes:
        self._calls += 1
        return bytes((self._calls * 31 + index) % 256 for index in range(length))


class InMemoryVaultStore:
    def __init__(self, header: VaultHeader | None = None) -> None:
        self._header = header
        self.saved: list[VaultHeader] = []

    @property
    def header(self) -> VaultHeader | None:
        return self._header

    def exists(self) -> bool:
        return self._header is not None

    def load(self) -> VaultHeader:
        if self._header is None:
            raise VaultNotInitializedError()
        return self._header

    def save(self, header: VaultHeader) -> None:
        self._header = header
        self.saved.append(header)

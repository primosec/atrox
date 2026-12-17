from __future__ import annotations

import argon2
import pytest

from atrox.domain.entities import KdfParameters
from atrox.domain.errors import ConfigurationError
from atrox.infrastructure.security.argon2_hasher import Argon2PasswordHasher
from atrox.infrastructure.security.argon2_key_deriver import Argon2KeyDeriver

pytestmark = pytest.mark.unit

FAST_KDF = KdfParameters(time_cost=1, memory_cost_kib=1_024, parallelism=1)
SALT = b"\x11" * 32
PASSWORD = "Senha-Forte-2026!"


@pytest.fixture
def hasher() -> Argon2PasswordHasher:
    return Argon2PasswordHasher(argon2.PasswordHasher(time_cost=1, memory_cost=1_024, parallelism=1))


class TestArgon2PasswordHasher:
    def test_hash_is_argon2id_phc_string_without_password(self, hasher: Argon2PasswordHasher) -> None:
        encoded = hasher.hash(PASSWORD)

        assert encoded.startswith("$argon2id$")
        assert PASSWORD not in encoded

    def test_hashes_are_salted(self, hasher: Argon2PasswordHasher) -> None:
        assert hasher.hash(PASSWORD) != hasher.hash(PASSWORD)

    def test_verify_accepts_correct_password(self, hasher: Argon2PasswordHasher) -> None:
        assert hasher.verify(hasher.hash(PASSWORD), PASSWORD)

    def test_verify_rejects_wrong_password(self, hasher: Argon2PasswordHasher) -> None:
        assert not hasher.verify(hasher.hash(PASSWORD), PASSWORD + "x")

    @pytest.mark.parametrize("garbage", ["", "texto qualquer", "$argon2id$v=19$m=1,t=1,p=1$????$????"])
    def test_verify_rejects_garbage_hash(self, hasher: Argon2PasswordHasher, garbage: str) -> None:
        assert not hasher.verify(garbage, PASSWORD)

    def test_needs_rehash_detects_weaker_parameters(self, hasher: Argon2PasswordHasher) -> None:
        weak_hash = hasher.hash(PASSWORD)

        assert Argon2PasswordHasher().needs_rehash(weak_hash)
        assert not hasher.needs_rehash(weak_hash)

    def test_needs_rehash_for_garbage(self, hasher: Argon2PasswordHasher) -> None:
        assert hasher.needs_rehash("garbage")

    def test_default_parameters_hash_and_verify(self) -> None:
        default = Argon2PasswordHasher()

        assert default.verify(default.hash(PASSWORD), PASSWORD)


class TestArgon2KeyDeriver:
    def test_derivation_is_deterministic(self) -> None:
        deriver = Argon2KeyDeriver()

        assert deriver.derive(PASSWORD, SALT, FAST_KDF) == deriver.derive(PASSWORD, SALT, FAST_KDF)

    def test_returns_mutable_buffer_of_sqlcipher_raw_key_length(self) -> None:
        key = Argon2KeyDeriver().derive(PASSWORD, SALT, FAST_KDF)

        assert isinstance(key, bytearray)
        assert len(key) == 32

    def test_salt_changes_key(self) -> None:
        deriver = Argon2KeyDeriver()

        assert deriver.derive(PASSWORD, SALT, FAST_KDF) != deriver.derive(PASSWORD, b"\x22" * 32, FAST_KDF)

    def test_password_changes_key(self) -> None:
        deriver = Argon2KeyDeriver()

        assert deriver.derive(PASSWORD, SALT, FAST_KDF) != deriver.derive(PASSWORD + "1", SALT, FAST_KDF)

    def test_parameters_change_key(self) -> None:
        deriver = Argon2KeyDeriver()
        stronger = KdfParameters(time_cost=2, memory_cost_kib=1_024, parallelism=1)

        assert deriver.derive(PASSWORD, SALT, FAST_KDF) != deriver.derive(PASSWORD, SALT, stronger)

    def test_unknown_parameter_version_is_rejected(self) -> None:
        parameters = KdfParameters(time_cost=1, memory_cost_kib=1_024, parallelism=1, version=2)

        with pytest.raises(ConfigurationError):
            Argon2KeyDeriver().derive(PASSWORD, SALT, parameters)

    def test_short_salt_is_rejected(self) -> None:
        with pytest.raises(ConfigurationError):
            Argon2KeyDeriver().derive(PASSWORD, b"\x01" * 8, FAST_KDF)

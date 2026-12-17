from __future__ import annotations

import pytest

from atrox.domain.errors import ConfigurationError
from atrox.infrastructure.security.memory import private_copy, wipe
from atrox.infrastructure.security.secure_random import MAX_TOKEN_BYTES, SystemSecureRandom

pytestmark = pytest.mark.unit


def test_secure_random_returns_requested_length() -> None:
    assert len(SystemSecureRandom().token_bytes(32)) == 32


def test_secure_random_values_differ() -> None:
    random = SystemSecureRandom()

    assert random.token_bytes(32) != random.token_bytes(32)


@pytest.mark.parametrize("length", [0, -1, MAX_TOKEN_BYTES + 1])
def test_secure_random_rejects_invalid_length(length: int) -> None:
    with pytest.raises(ConfigurationError):
        SystemSecureRandom().token_bytes(length)


def test_wipe_zeroes_buffer_in_place() -> None:
    buffer = bytearray(b"segredo")

    wipe(buffer)

    assert buffer == bytearray(7)


def test_wipe_accepts_none() -> None:
    wipe(None)


def test_private_copy_is_independent() -> None:
    original = bytearray(b"chave")

    copy = private_copy(original)
    wipe(original)

    assert copy == bytearray(b"chave")
    assert private_copy(None) is None

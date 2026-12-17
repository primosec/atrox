from __future__ import annotations

from argon2.low_level import Type, hash_secret_raw

from atrox.domain.entities import KdfParameters
from atrox.domain.errors import ConfigurationError

SUPPORTED_KDF_VERSION = 1
MIN_KDF_SALT_BYTES = 16


class Argon2KeyDeriver:
    def derive(self, password: str, salt: bytes, parameters: KdfParameters) -> bytearray:
        _ensure_supported(salt, parameters)
        raw_key = hash_secret_raw(
            secret=password.encode("utf-8"),
            salt=salt,
            time_cost=parameters.time_cost,
            memory_cost=parameters.memory_cost_kib,
            parallelism=parameters.parallelism,
            hash_len=parameters.key_length,
            type=Type.ID,
        )
        return bytearray(raw_key)


def _ensure_supported(salt: bytes, parameters: KdfParameters) -> None:
    if parameters.version != SUPPORTED_KDF_VERSION:
        raise ConfigurationError(f"Versão de parâmetros de derivação de chave não suportada: {parameters.version}")
    if len(salt) < MIN_KDF_SALT_BYTES:
        raise ConfigurationError("Salt de derivação de chave muito curto")

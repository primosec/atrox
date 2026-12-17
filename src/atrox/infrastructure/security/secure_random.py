from __future__ import annotations

import secrets

from atrox.domain.errors import ConfigurationError

MAX_TOKEN_BYTES = 4_096


class SystemSecureRandom:
    def token_bytes(self, length: int) -> bytes:
        if not 1 <= length <= MAX_TOKEN_BYTES:
            raise ConfigurationError(f"Tamanho de bytes aleatórios fora do intervalo permitido: {length}")
        return secrets.token_bytes(length)

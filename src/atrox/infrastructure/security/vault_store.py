from __future__ import annotations

from pathlib import Path

from atrox.domain.entities import VaultHeader
from atrox.domain.errors import VaultNotInitializedError
from atrox.infrastructure.platform.files import write_private_text
from atrox.infrastructure.security.vault_codec import InvalidVaultDocumentError, decode_vault, encode_vault

MAX_VAULT_BYTES = 64 * 1_024


class JsonVaultStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    @property
    def path(self) -> Path:
        return self._path

    def exists(self) -> bool:
        return self._path.is_file()

    def load(self) -> VaultHeader:
        return decode_vault(self._read_text())

    def save(self, header: VaultHeader) -> None:
        write_private_text(self._path, encode_vault(header))

    def _read_text(self) -> str:
        try:
            with self._path.open("rb") as handle:
                raw = handle.read(MAX_VAULT_BYTES + 1)
        except FileNotFoundError as error:
            raise VaultNotInitializedError() from error
        except OSError as error:
            raise InvalidVaultDocumentError("não foi possível ler o arquivo") from error
        if len(raw) > MAX_VAULT_BYTES:
            raise InvalidVaultDocumentError("tamanho acima do limite permitido")
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError as error:
            raise InvalidVaultDocumentError("codificação diferente de UTF-8") from error
